import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from backend import backend
from backend.hybrid import anchored, excerpt, fuse, identity
from evaluation.compare import metrics


class Algorithms(unittest.TestCase):
    def test_repeated_ids(self):
        self.assertEqual(fuse([1, 1, 2], [2, 3]), [2, 1, 3])

    def test_anchor(self):
        self.assertEqual(anchored([3, 2, 1, 4], [1, 4, 2, 5, 3]), [3, 2, 1, 4, 5])

    def test_excerpt(self):
        body = "water " * 300 + "Lithium makes battery storage possible."
        self.assertIn("Lithium", excerpt(body, {"lithium", "battery"}))

    def test_zero(self):
        self.assertEqual(metrics([], 2)["f1"], 0)
        self.assertEqual(metrics([2], 2)["rr"], 0.5)

    def test_canonical(self):
        self.assertEqual(
            identity("https://Example.org/a/#x"), identity("http://example.org/a")
        )
        self.assertIsNone(identity("N/A"))


@unittest.skipUnless(os.getenv("HYBRID_DIR"), "Requires a local archive")
class Integration(unittest.TestCase):
    def test_live_adapter(self):
        query = "How does agrivoltaics combine farming with solar power?"
        for mode in ("bm25", "hybrid", "anchored"):
            with patch.object(backend, "RETRIEVAL_MODE", mode):
                search = backend.build_retriever()
                self.assertFalse(search.invoke(""))
                with ThreadPoolExecutor(2) as pool:
                    runs = list(pool.map(search.invoke, [query, query]))
                self.assertEqual(runs[0], runs[1])
                self.assertEqual(len({identity(d.metadata["url"]) for d in runs[0]}), 5)
                self.assertTrue(
                    all(d.page_content and d.metadata["title"] for d in runs[0])
                )
