"""Build the GPU upload from a fixed list of working-tree files."""
from zipfile import ZipFile, ZIP_DEFLATED

from .study import ROOT

FILES = (
    "requirements-gpu.txt", "notebooks/benchmark.ipynb", "rq11/__init__.py",
    "rq11/study.py", "rq11/generate.py", "rq11/batch.py", "rq11/score.py",
)


if __name__ == "__main__":
    path = ROOT / "rq11-benchmark.zip"
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        for name in FILES:
            archive.write(ROOT / name, name)
    print(path)
