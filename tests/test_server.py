import sys
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from rq11 import generate, study
from server import check, model, pack


class ServerTests(unittest.TestCase):
    def test_benchmark_gate(self):
        def trial(n):
            return dict(batch_size=n, seconds=100, status="complete", changed_responses=[], changed_blocks=[])
        report = dict(sample_size=16, longest_input=1903, max_new_tokens=1024, environment={},
                      trials=[trial(1), trial(2), dict(batch_size=4, status="out_of_memory")])
        with patch("builtins.print"):
            check.approve(report, 2, 1024, {})
        for size, limit, env in [(4, 1024, {}), (2, 128, {}), (2, 1024, {"gpu": "other"})]:
            with self.assertRaises(ValueError):
                check.approve(report, size, limit, env)
        report["trials"][1]["changed_responses"] = ["drift"]
        with self.assertRaises(ValueError):
            check.approve(report, 2, 1024, {})

    def test_cache_integrity(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "blob"
            path.write_bytes(b"hello\n")
            self.assertTrue(model.valid(path, 6, "ce013625030ba8dba906f756967f9e9ca394464a"))
            self.assertTrue(model.valid(path, 6, study.digest(b"hello\n")))
            self.assertFalse(model.valid(path, 6, study.digest(b"wrong\n")))
            self.assertFalse(model.valid(path, 7, study.digest(b"hello\n")))
        spec = json.loads((study.ROOT / "server/model.json").read_bytes())
        self.assertEqual(study.MODEL_REV, spec["revision"])
        self.assertEqual(len([s for s in spec["files"] if s.endswith(".safetensors")]), 2)

    @unittest.skipUnless((study.DATA / study.SCRIPT).exists(), "prepare inputs first")
    def test_capacity(self):
        with TemporaryDirectory() as temp, patch.object(check, "CAPACITY", Path(temp)), patch("builtins.print"):
            ref = json.loads((study.ROOT / "reports/t4-capacity.json").read_bytes())
            generate.save(check.CAPACITY / "manifest.json", ref)
            path = check.CAPACITY / "responses" / generate.filename(ref)
            generate.save(path, dict(ref, at_cap=True, output_tokens=1024))
            check.capacity()
            generate.save(path, dict(ref, at_cap=False, output_tokens=300))
            with self.assertRaises(ValueError):
                check.capacity()

    def test_package_allowlist(self):
        for name in pack.FILES:
            self.assertTrue((study.ROOT / name).is_file())
            self.assertNotIn(Path(name).parts[0], ("runs", "tmp", ".git", "dist", "incoenv"))

    @unittest.skipUnless((study.DATA / study.SCRIPT).exists(), "prepare inputs first")
    def test_trial_and_resume_gate(self):
        with TemporaryDirectory() as temp, patch("builtins.print"):
            root = Path(temp)
            with patch.multiple(check, RUNS=root, CAPACITY=root / "capacity", FULL=root / "full"):
                ref = json.loads((study.ROOT / "reports/t4-capacity.json").read_bytes())
                env = {k: ref[k] for k in ("model", "revision", "study_revision")}
                generate.save(check.CAPACITY / "manifest.json", dict(
                    env, datasets=list(study.SIZES), batch_size=1, max_new_tokens=1024))
                path = check.CAPACITY / "responses" / generate.filename(ref)
                generate.save(path, dict(ref, at_cap=True, output_tokens=1024))
                trials = [dict(batch_size=n, seconds=100, status="complete",
                               changed_responses=[], changed_blocks=[]) for n in [1, 2]]
                for folder, limit in [("screen", 128), ("length-2", 1024), ("length-1", 1024)]:
                    generate.save(root / folder / "benchmark.json", dict(environment=env,
                                  sample_size=16, longest_input=1903, max_new_tokens=limit, trials=trials))
                check.gate(2, "length")
                self.assertFalse(check.FULL.exists())
                check.gate(2, "full")
                check.gate(2, "full")
                with self.assertRaises(ValueError):
                    check.gate(1, "full")


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux rental monitor")
class MonitorTests(unittest.TestCase):
    def test_partial_progress(self):
        from server import monitor
        with TemporaryDirectory() as temp:
            path = Path(temp)
            generate.save(path / "good.json", dict(dataset="apps", seconds=3, output_tokens=120))
            (path / "bad.json").write_text("{")
            (path / "partial.tmp").write_text("{")
            counts, seconds, tokens, latest, bad = monitor.progress(path)
            self.assertEqual((counts["apps"], seconds, tokens, bad), (1, 3, 120, 1))
            self.assertIsNotNone(latest)

    def test_lock(self):
        import fcntl
        from server import monitor
        with TemporaryDirectory() as temp:
            path = Path(temp) / "lock"
            with path.open("w") as stream, patch.object(monitor, "Path", return_value=path):
                fcntl.flock(stream, fcntl.LOCK_EX)
                self.assertTrue(monitor.active())
            with patch.object(monitor, "Path", return_value=path):
                self.assertFalse(monitor.active())


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux rental monitor")
class TelemetryTests(unittest.TestCase):
    def test_log_allowlist(self):
        from server import telemetry
        with TemporaryDirectory() as temp:
            path = Path(temp)
            (path / "setup.log").write_text("password=secret\nBatch 2/10 | session ETA 1.5 min\n"
                                            "Checking config.json (760 bytes)\nRaw response: xyz\n")
            with patch.object(telemetry, "Path", return_value=path):
                self.assertEqual(telemetry.events(), ["Checking config.json (760 bytes)",
                                                     "Batch 2/10 | session ETA 1.5 min"])

    def test_gpu_snapshot(self):
        from server import telemetry
        with patch.object(telemetry.subprocess, "check_output",
                          return_value="RTX 4090, 98, 18240, 24564, 71, [N/A]\n"):
            gpu = telemetry.gpu()
        self.assertEqual(gpu["load"], 98)
        self.assertEqual(gpu["capacity"], 24564)
        self.assertIsNone(gpu["power"])
