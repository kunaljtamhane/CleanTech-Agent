"""Audit token coverage independently of the saved index, without paid calls."""

import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer

from backend.passages import OVERLAP, TITLE, WINDOW, windows


def audit(root):
    tokenizer = Tokenizer.from_file(str(root / "models/encoder/tokenizer.json"))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    path = root / "passages/locations.bin"
    locations = (
        np.memmap(path, mode="r", dtype=np.int64).reshape(-1, 3)
        if path.exists()
        else None
    )
    if locations is not None:
        vectors = np.memmap(
            path.with_name("vectors.bin"), mode="r", dtype=np.float32
        ).reshape(-1, 384)
        if len(vectors) != len(locations):
            raise ValueError("Vector count differs from location count")
        for pos in range(0, len(vectors), 4096):
            if not np.allclose(
                np.linalg.norm(vectors[pos : pos + 4096], axis=1), 1, atol=1e-5
            ):
                raise ValueError(f"Non-unit passage vectors near {pos}")
    count = passages = tokens = empty = 0
    with closing(
        sqlite3.connect(
            (root / "articles.db").resolve().as_uri() + "?mode=ro&immutable=1", uri=True
        )
    ) as db:
        for key, title, body in db.execute(
            "SELECT rowid,title,body FROM articles ORDER BY rowid"
        ):
            count += 1
            original = tokenizer.encode(body, add_special_tokens=False).ids
            empty += int(not original)
            tokens += len(original)
            restored = []
            right = 0
            for pos, (left, end, ids) in enumerate(windows(tokenizer, title, body)):
                if locations is not None and tuple(locations[passages]) != (
                    key,
                    left,
                    end,
                ):
                    raise ValueError(f"Index offset mismatch for article {key}")
                passages += 1
                if left > right or end < right or len(ids) > TITLE + WINDOW + 3:
                    raise ValueError(f"Invalid bounds at article {key}")
                right = end
                prefix = (
                    len(ids) - 1 - min(WINDOW, len(original) - pos * (WINDOW - OVERLAP))
                )
                restored.extend(ids[prefix + (OVERLAP if pos else 0) : -1])
            if original != restored or right != len(body):
                raise ValueError(f"Missing content at article {key}")
    if locations is not None and len(locations) != passages:
        raise ValueError("Unexpected additional passages")
    print(
        f"{count} articles, {tokens} body tokens, {passages} passages, {empty} tokenless bodies. Coverage verified."
    )


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
