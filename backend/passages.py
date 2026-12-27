"""Build a resumable, token-window index from the existing immutable article archive."""

import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import numpy as np

if __package__:
    from .hybrid import MODELS, MiniLM, digest
else:
    from hybrid import MODELS, MiniLM, digest

WINDOW = 192
OVERLAP = 32
TITLE = 24
SHARD = 256


def windows(tokenizer, title, body):
    # Slice token IDs directly. Retokenizing substrings can truncate word pieces.
    prefix = [tokenizer.token_to_id("[CLS]")] + tokenizer.encode(
        title, add_special_tokens=False
    ).ids[:TITLE]
    sep = tokenizer.token_to_id("[SEP]")
    encoded = tokenizer.encode(body, add_special_tokens=False)
    ids, offsets = encoded.ids, encoded.offsets
    for start in range(0, max(1, len(ids)), WINDOW - OVERLAP):
        end = min(start + WINDOW, len(ids))
        left = offsets[start][0] if start else 0
        right = offsets[end - 1][1] if end < len(ids) else len(body)
        yield left, right, prefix + [sep] + ids[start:end] + [sep]
        if end == len(ids):
            break


def encode(model, rows):
    vectors = np.empty((len(rows), 384), dtype=np.float32)
    order = sorted(range(len(rows)), key=lambda i: len(rows[i]))
    for pos in range(0, len(order), 32):
        indices = order[pos : pos + 32]
        data = np.zeros((len(indices), len(rows[indices[-1]])), dtype=np.int64)
        mask = np.zeros_like(data)
        for j, i in enumerate(indices):
            data[j, : len(rows[i])] = rows[i]
            mask[j, : len(rows[i])] = 1
        vectors[indices] = model.infer(
            {
                "input_ids": data,
                "attention_mask": mask,
                "token_type_ids": np.zeros_like(data),
            }
        )
    return vectors


def build(root):
    model = MiniLM(root, "encoder")
    model.tokenizer.no_truncation()
    model.tokenizer.no_padding()
    base = root / "passages"
    base.mkdir(exist_ok=True)
    with closing(
        sqlite3.connect(
            (root / "articles.db").resolve().as_uri() + "?mode=ro&immutable=1", uri=True
        )
    ) as db:
        archive = json.loads(db.execute("SELECT data FROM manifest").fetchone()[0])
        config = {
            "archive": archive,
            "window": WINDOW,
            "overlap": OVERLAP,
            "title": TITLE,
            "encoder": MODELS["encoder"][1],
            "shard": SHARD,
            "version": 1,
        }
        meta = base / "config.json"
        if meta.exists() and json.loads(meta.read_text()) != config:
            raise ValueError("Incompatible partial index")
        meta.write_text(json.dumps(config))
        cursor = db.execute("SELECT rowid,title,body FROM articles ORDER BY rowid")
        paths = []
        while batch := cursor.fetchmany(SHARD):
            path = base / f"part-{len(paths):04}.npz"
            paths.append(path)
            if path.exists():
                continue
            rows, locations = [], []
            for key, title, body in batch:
                for left, right, ids in windows(model.tokenizer, title, body):
                    locations.append((key, left, right))
                    rows.append(ids)
            temp = path.with_suffix(".partial.npz")
            np.savez(
                temp,
                locations=np.asarray(locations, dtype=np.int64),
                vectors=encode(model, rows),
            )
            temp.replace(path)
            print(
                f"{len(paths)} / {(archive['count'] + SHARD - 1) // SHARD} shards, {len(rows)} passages",
                flush=True,
            )
    count = 0
    with (
        (base / "vectors.tmp").open("wb") as v,
        (base / "locations.tmp").open("wb") as loc,
    ):
        for path in paths:
            with np.load(path) as data:
                vec, positions = data["vectors"], data["locations"]
                if vec.shape != (len(positions), 384) or not np.isfinite(vec).all():
                    raise ValueError(path)
                vec.tofile(v)
                positions.tofile(loc)
                count += len(positions)
    for name in ("vectors", "locations"):
        (base / (name + ".tmp")).replace(base / (name + ".bin"))
    config.update(
        count=count,
        vectors=digest(base / "vectors.bin"),
        locations=digest(base / "locations.bin"),
    )
    temp = base / "manifest.tmp"
    temp.write_text(json.dumps(config))
    temp.replace(base / "manifest.json")
    print("Indexed", count, flush=True)


class PassageIndex:
    """Read-only passage vectors grouped by source article, with per-query scores."""

    def __init__(self, root, archive, urls):
        base = root / "passages"
        self.manifest = info = json.loads((base / "manifest.json").read_text())
        if (
            info["archive"] != archive
            or info["encoder"] != MODELS["encoder"][1]
            or info["version"] != 1
            or info["window"] != WINDOW
            or info["overlap"] != OVERLAP
            or info["title"] != TITLE
        ):
            raise ValueError("Passage index does not match archive or model")
        for name in ("locations", "vectors"):
            if digest(base / (name + ".bin")) != info[name]:
                raise ValueError(f"Damaged passage {name}")
        count = info["count"]
        self.locations = np.memmap(
            base / "locations.bin", dtype=np.int64, mode="r", shape=(count, 3)
        )
        self.matrix = np.memmap(
            base / "vectors.bin", dtype=np.float32, mode="r", shape=(count, 384)
        )
        self.starts = np.r_[0, np.flatnonzero(np.diff(self.locations[:, 0])) + 1]
        self.ids = self.locations[self.starts, 0].tolist()
        if self.ids != sorted(urls) or len(self.ids) != archive["count"]:
            raise ValueError("Passages do not cover all article IDs")
        self.groups = dict(
            zip(self.ids, zip(self.starts, np.r_[self.starts[1:], count]))
        )

    def rank(self, query_vector):
        similarities = self.matrix @ query_vector
        maxima = np.maximum.reduceat(similarities, self.starts)
        order = np.argsort(-maxima, kind="stable")
        return (self.ids[i] for i in order), similarities

    def best(self, key, similarities, body, neighbors=False):
        first, end = self.groups[key]
        idx = first + np.argmax(similarities[first:end])
        # Expand inside this article only, without changing its score or citation ID.
        left = self.locations[max(first, idx - int(neighbors)), 1]
        right = self.locations[min(end - 1, idx + int(neighbors)), 2]
        if not 0 <= left <= right <= len(body):
            raise ValueError("Invalid passage bounds")
        return body[left:right], {
            "passage_index": int(idx - first),
            "start_char": int(left),
            "end_char": int(right),
        }


if __name__ == "__main__":
    build(Path(sys.argv[1]))
