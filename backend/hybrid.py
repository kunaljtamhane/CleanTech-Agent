"""Article-level lexical and semantic retrieval, with no external model calls."""

import ast
import csv
import hashlib
import json
import sqlite3
import sys
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

ort.disable_telemetry_events()

MODELS = {
    "encoder": (
        "sentence-transformers/all-MiniLM-L6-v2",
        "1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
        "4278337fd0ff3c68bfb6291042cad8ab363e1d9fbc43dcb499fe91c871902474",
        "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    ),
    "reranker": (
        "cross-encoder/ms-marco-MiniLM-L-6-v2",
        "233902d25c440f23af6f7d6e94d2946bac0bee0a",
        "3573b6b9593cb2f75987a31815d409ca3dd8808629118fd20451bb1a5d90cec7",
        "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
    ),
}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def identity(url):
    parsed = urlsplit(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return None
    return (
        parsed.netloc.lower()
        + parsed.path.rstrip("/")
        + ("?" + parsed.query if parsed.query else "")
    )


class MiniLM:
    def __init__(self, root, role):
        base = root / "models" / role
        weights, vocab = base / "model.onnx", base / "tokenizer.json"
        if (digest(weights), digest(vocab)) != MODELS[role][2:]:
            raise ValueError(f"Unexpected {role} weights or tokenizer")
        self.tokenizer = Tokenizer.from_file(str(vocab))
        self.tokenizer.enable_truncation(max_length=128 if role == "encoder" else 256)
        self.tokenizer.enable_padding()
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 4
        opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.session = ort.InferenceSession(
            str(weights), opts, providers=["CPUExecutionProvider"]
        )

    def predict(self, texts):
        enc = self.tokenizer.encode_batch(texts)
        inputs = {
            name: np.asarray([getattr(e, attr) for e in enc], dtype=np.int64)
            for name, attr in [
                ("input_ids", "ids"),
                ("attention_mask", "attention_mask"),
                ("token_type_ids", "type_ids"),
            ]
        }
        return self.infer(inputs)

    def infer(self, inputs):
        result = self.session.run(None, inputs)[0]
        if result.ndim == 2:
            return result[:, 0]
        mask = inputs["attention_mask"][:, :, None].astype(np.float32)
        pooled = (result * mask).sum(1) / mask.sum(1)
        return pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12)


def build(archive, root):
    model = MiniLM(root, "encoder")
    csv.field_size_limit(10_000_000)
    target = root / "articles.db"
    if target.exists():
        raise FileExistsError("Use a new directory for each index version")
    db = sqlite3.connect(target)
    db.execute(
        "CREATE VIRTUAL TABLE articles USING fts5(title,body,url UNINDEXED,domain UNINDEXED,date UNINDEXED,tokenize='porter unicode61')"
    )
    db.execute("CREATE TABLE vectors(id INTEGER PRIMARY KEY, value BLOB)")
    db.execute("CREATE TABLE manifest(data TEXT)")
    batch = []

    def flush():
        vectors = model.predict([text for _, text in batch])
        db.executemany(
            "INSERT INTO vectors VALUES(?,?)",
            [(k, v.tobytes()) for (k, _), v in zip(batch, vectors)],
        )
        batch.clear()

    with archive.open(encoding="utf-8-sig", newline="") as handle:
        for n, row in enumerate(csv.DictReader(handle), 1):
            key = int(row.get("", row.get("Unnamed: 0")))
            body = row["content"]
            if body.startswith("["):
                body = " ".join(ast.literal_eval(body))
            db.execute(
                "INSERT INTO articles(rowid,title,body,url,domain,date) VALUES(?,?,?,?,?,?)",
                (key, row["title"], body, row["url"], row["domain"], row["date"]),
            )
            batch.append((key, row["title"] + " " + body[:1200]))
            if len(batch) == 32:
                flush()
            if n % 1024 == 0:
                db.commit()
                print(n, flush=True)
    if batch:
        flush()
    db.execute(
        "INSERT INTO manifest VALUES(?)",
        (
            json.dumps(
                {
                    "count": n,
                    "archive": digest(archive),
                    "encoder": MODELS["encoder"][1],
                    "tokens": 128,
                }
            ),
        ),
    )
    db.commit()
    db.close()
    print("Indexed", n, flush=True)


if __package__:
    from .lexical import terms
else:
    from lexical import terms


def fuse(*rankings, offset=60):
    scores = {}
    for ranking in rankings:
        for rank, key in enumerate(dict.fromkeys(ranking), 1):
            scores[key] = scores.get(key, 0) + 1 / (offset + rank)
    return sorted(scores, key=lambda key: (-scores[key], key))


def excerpt(body, words):
    """Keep one contiguous passage with high coverage of the query terms."""
    parts = [body[i : i + 960] for i in range(0, len(body), 760)]
    return max(parts, key=lambda p: len(words.intersection(terms(p))), default="")


def anchored(lexical, reranked):
    return list(dict.fromkeys(lexical[:3] + reranked))[:20]


class HybridRetriever:
    def __init__(self, root, k=5, mode="hybrid"):
        self.passages = None
        use_passages = mode in (
            "passage",
            "passage_hybrid",
            "passage_anchored",
            "passage_rrf",
        )
        if not use_passages and mode not in ("hybrid", "bm25", "anchored"):
            raise ValueError(f"Unknown retrieval mode: {mode}")
        self.mode = "vector" if mode == "passage" else mode.removeprefix("passage_")
        self.k = k
        if not 1 <= k <= 20:
            raise ValueError("Hybrid search requires 1–20 results")
        self.uri = (root / "articles.db").resolve().as_uri() + "?mode=ro&immutable=1"
        if mode != "bm25":
            self.encoder = MiniLM(root, "encoder")
            if mode not in ("passage", "passage_rrf"):
                self.reranker = MiniLM(root, "reranker")
        with self.connect() as db:
            self.manifest = json.loads(
                db.execute("SELECT data FROM manifest").fetchone()[0]
            )
            self.urls = {
                i: identity(url)
                for i, url in db.execute("SELECT rowid,url FROM articles")
            }
            if mode == "bm25":
                return
            if use_passages:
                if __package__:
                    from .passages import PassageIndex
                else:
                    from passages import PassageIndex
                self.passages = PassageIndex(root, self.manifest, self.urls)
                return
            ids, values = zip(*db.execute("SELECT id,value FROM vectors ORDER BY id"))
        if (
            len(ids) != self.manifest["count"]
            or self.urls.keys() != set(ids)
            or self.manifest["encoder"] != MODELS["encoder"][1]
            or self.manifest["tokens"] != 128
        ):
            raise ValueError("Incomplete index or incompatible encoder")
        self.ids = ids
        self.matrix = np.frombuffer(b"".join(values), dtype=np.float32).reshape(
            len(ids), 384
        )

    def connect(self):
        from contextlib import closing

        return closing(sqlite3.connect(self.uri, uri=True))

    def unique(self, ids, limit=50):
        seen = set()
        result = []
        for key in ids:
            url = self.urls[key]
            if url and url not in seen:
                result.append(key)
                seen.add(url)
                if len(result) == limit:
                    break
        return result

    def search(self, query):
        query = query[:4000].strip()
        if not query:
            return {k: [] for k in ("bm25", "vector", "rrf", "hybrid", "anchored")}, {}
        keywords = terms(query)[:64]
        match = " OR ".join('"' + t + '"' for t in keywords)
        with self.connect() as db:
            lexical = (
                self.unique(
                    row[0]
                    for row in db.execute(
                        "SELECT rowid FROM articles WHERE articles MATCH ? ORDER BY bm25(articles),rowid",
                        (match,),
                    )
                )
                if match
                else []
            )
            if self.mode == "bm25":
                return {"bm25": lexical}, self.documents(
                    db, lexical[: self.k], keywords
                )
            vector = self.encoder.predict([query])[0]
            similarities = None
            if self.passages:
                order, similarities = self.passages.rank(vector)
                dense = self.unique(order)
                if self.mode == "vector":
                    return {"vector": dense}, self.documents(
                        db, dense[: self.k], keywords, similarities
                    )
            else:
                dense = self.unique(
                    self.ids[i]
                    for i in np.argsort(-(self.matrix @ vector), kind="stable")
                )
            # Merge by article identity even if two rows share a URL.
            representatives = {self.urls[i]: i for i in dense + lexical}
            dense = [representatives[self.urls[i]] for i in dense]
            candidates = fuse(lexical, dense)[:20]
            if self.mode == "rrf":
                return {"rrf": candidates}, self.documents(
                    db, candidates[: self.k], keywords, similarities
                )
            docs = self.documents(
                db,
                list(dict.fromkeys(candidates + lexical[:3])),
                keywords,
                similarities,
            )
        pairs = [(query, docs[i][1]["title"] + " " + docs[i][0]) for i in candidates]
        logits = self.reranker.predict(pairs) if pairs else []
        ranked = [i for _, i in sorted(zip(logits, candidates), key=lambda p: -p[0])]
        return {
            "bm25": lexical,
            "vector": dense,
            "rrf": candidates,
            "hybrid": ranked,
            "anchored": anchored(lexical, ranked),
        }, docs

    def documents(self, db, ids, keywords, similarities=None):
        docs = {}
        for i in ids:
            title, body, url, domain, date = db.execute(
                "SELECT title,body,url,domain,date FROM articles WHERE rowid=?", (i,)
            ).fetchone()
            metadata = {"title": title, "url": url, "domain": domain, "date": date}
            if self.passages:
                text, offsets = self.passages.best(
                    i, similarities, body, neighbors=self.mode == "rrf"
                )
                metadata.update(offsets)
            else:
                text = excerpt(body, set(keywords))
            docs[i] = text, metadata
        return docs

    def invoke(self, query):
        from langchain_core.documents import Document

        results, docs = self.search(query)
        return [
            Document(page_content=docs[i][0], metadata=docs[i][1])
            for i in results[self.mode][: self.k]
        ]


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]))
