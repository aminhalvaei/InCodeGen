"""Build the small, private rental archive from an explicit list of project files."""
from pathlib import Path
import subprocess
import tarfile

from rq11 import study

FILES = """
requirements-gpu.txt targets.csv reports/audit.json reports/token_plan.json
reports/t4-capacity.json rq11/__init__.py rq11/batch.py rq11/generate.py
rq11/score.py rq11/study.py rq11/compare_batches.py rq11/pilot.py rq11/pilot_wasi.py server/sequence.py server/batch_reports.py tests/test_batch.py tests/test_study.py
server/__init__.py server/model.json server/model.py server/requirements.txt
server/run.sh server/monitor.py server/telemetry.py server/check.py server/README.md
""".split()


def main():
    root = study.ROOT
    for name in study.HASHES:
        study.read(name)
    dist = root / "dist"
    dist.mkdir(exist_ok=True)
    pack = dist / "rq11-4090.tar.gz"
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root)
    (dist / "BASE_COMMIT").write_bytes(revision)
    inputs = {name: root / name for name in FILES}
    inputs.update({"data/" + name: study.DATA / name for name in study.HASHES})
    inputs["BASE_COMMIT"] = dist / "BASE_COMMIT"
    checks = []
    with tarfile.open(pack, "w:gz") as archive:
        for name, path in inputs.items():
            if path.is_symlink() or not path.is_file():
                raise ValueError(f"Expected regular file {path}")
            checks.append(f"{study.digest(path.read_bytes())}  {name}\n")
            archive.add(path, "rq11-4090/" + name, recursive=False)
        (dist / "SHA256SUMS").write_text("".join(checks))
        archive.add(dist / "SHA256SUMS", "rq11-4090/SHA256SUMS")
    pack.chmod(0o600)
    pack.with_suffix(".gz.sha256").write_text(f"{study.digest(pack.read_bytes())}  {pack.name}\n")
    print(pack)


if __name__ == "__main__":
    main()
