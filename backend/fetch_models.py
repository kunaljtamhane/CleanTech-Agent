"""Fetch only the pinned ONNX and tokenizer files, never remote Python code."""

import sys
from pathlib import Path
from shutil import copyfileobj
from urllib.request import urlopen

from hybrid import MODELS, digest


def fetch(root):
    for role, (name, revision, weights, tokenizer) in MODELS.items():
        directory = root / "models" / role
        directory.mkdir(parents=True, exist_ok=True)
        for remote, local, checksum in [
            ("onnx/model_qint8_arm64.onnx", "model.onnx", weights),
            ("tokenizer.json", "tokenizer.json", tokenizer),
        ]:
            path = directory / local
            if path.exists() and digest(path) == checksum:
                continue
            temp = directory / (local + ".part")
            with (
                urlopen(
                    f"https://huggingface.co/{name}/resolve/{revision}/{remote}",
                    timeout=90,
                ) as resp,
                temp.open("wb") as f,
            ):
                copyfileobj(resp, f)
            if digest(temp) != checksum:
                raise ValueError(f"Unexpected download for {name} {remote}")
            temp.replace(path)


if __name__ == "__main__":
    fetch(Path(sys.argv[1]))
