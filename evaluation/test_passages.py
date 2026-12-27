import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import Whitespace

from backend import backend
from backend.hybrid import MODELS, digest, identity
from backend.passages import OVERLAP, TITLE, WINDOW, PassageIndex, windows
from evaluation.passage_compare import normalize


class Windows(unittest.TestCase):
    def setUp(self):
        self.tok = Tokenizer(
            WordLevel({"[UNK]": 0, "[CLS]": 1, "[SEP]": 2}, unk_token="[UNK]")
        )
        self.tok.pre_tokenizer = Whitespace()

    def test_boundary(self):
        for n, expected in [
            (1, 1),
            (WINDOW, 1),
            (WINDOW + 1, 2),
            (WINDOW * 2 - OVERLAP, 2),
        ]:
            body = " ".join("énergie" + str(i) for i in range(n))
            rows = list(windows(self.tok, "title " * 100, body))
            self.assertEqual(len(rows), expected)
            self.assertEqual(rows[0][0], 0)
            self.assertEqual(rows[-1][1], len(body))
            self.assertLessEqual(max(len(r[2]) for r in rows), WINDOW + TITLE + 3)
            if expected > 1:
                self.assertEqual(len(body[rows[1][0] : rows[0][1]].split()), OVERLAP)

    def test_normalization(self):
        self.assertEqual(normalize("Wind, energy."), normalize("WIND energy"))


class Index(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        base = self.root / "passages"
        base.mkdir()
        mat = np.zeros((3, 384), dtype=np.float32)
        mat[0, 1] = 1
        mat[1, 0] = 1
        mat[2, 2] = 1
        mat.tofile(base / "vectors.bin")
        np.array([[1, 0, 6], [1, 5, 11], [3, 0, 5]], dtype=np.int64).tofile(
            base / "locations.bin"
        )
        self.archive = {"count": 2}
        manifest = {
            "archive": self.archive,
            "encoder": MODELS["encoder"][1],
            "count": 3,
            "window": WINDOW,
            "overlap": OVERLAP,
            "title": TITLE,
            "version": 1,
            "locations": digest(base / "locations.bin"),
            "vectors": digest(base / "vectors.bin"),
        }
        (base / "manifest.json").write_text(json.dumps(manifest))

    def test_best_passage_per_article(self):
        index = PassageIndex(self.root, self.archive, [1, 3])
        order, scores = index.rank(index.matrix[1])
        self.assertEqual(list(order), [1, 3])
        text, meta = index.best(1, scores, "early final")
        self.assertEqual(text, " final")
        self.assertEqual(
            index.best(1, scores, "early final", neighbors=True)[0], "early final"
        )
        self.assertEqual(index.best(3, scores, "short", neighbors=True)[0], "short")
        self.assertEqual(meta["start_char"], 5)
        self.assertEqual(meta["passage_index"], 1)
        _second, other = index.rank(index.matrix[0])
        self.assertEqual(index.best(1, other, "early final")[1]["start_char"], 0)
        self.assertEqual(index.best(1, scores, "early final")[1]["start_char"], 5)

    def test_mismatched_archive(self):
        with self.assertRaises(ValueError):
            PassageIndex(self.root, {"count": 3}, [1, 3])

    def test_mismatched_ids(self):
        with self.assertRaises(ValueError):
            PassageIndex(self.root, self.archive, [1, 2])

    def test_corruption(self):
        (self.root / "passages" / "vectors.bin").write_bytes(b"truncated")
        with self.assertRaises(ValueError):
            PassageIndex(self.root, self.archive, [1, 3])


@unittest.skipUnless(
    os.getenv("HYBRID_DIR")
    and (Path(os.getenv("HYBRID_DIR", "")) / "passages/manifest.json").exists(),
    "Requires passage index",
)
class FullIndex(unittest.TestCase):
    def test_document_provenance(self):
        for mode in ("passage", "passage_hybrid", "passage_anchored", "passage_rrf"):
            with patch.object(backend, "RETRIEVAL_MODE", mode):
                retriever = backend.build_retriever()
                self.assertEqual(retriever.invoke(""), [])
                docs = retriever.invoke("How does geothermal heating work in Slovakia?")
                self.assertEqual(
                    len({identity(doc.metadata["url"]) for doc in docs}), 5
                )
                with retriever.connect() as db:
                    for doc in docs:
                        info = doc.metadata
                        bodies = db.execute(
                            "SELECT body FROM articles WHERE url=?", (info["url"],)
                        )
                        self.assertTrue(
                            any(
                                body[info["start_char"] : info["end_char"]]
                                == doc.page_content
                                for (body,) in bodies
                            )
                        )
