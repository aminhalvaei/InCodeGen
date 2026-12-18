import csv
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from rq11 import compare_batches as compare, generate, study
from server import check, sequence


def row(text, passed):
    return dict(response_sha256=text, block_sha256=text, tests=["pass" if passed else "fail"],
                suite="pass" if passed else "fail", numpy=False, seconds=2, output_tokens=10, peak=2**30)


class ComparisonTests(unittest.TestCase):
    def test_paired(self):
        a = {1: row("x", True), 2: row("y", False)}
        b = {2: row("z", True), 1: row("x", True)}
        result = compare.paired(a, b)
        self.assertEqual(result["response_change_pct"], 50)
        self.assertEqual(result["a_only_pass"], 0)
        self.assertEqual(result["b_only_pass"], 1)
        with self.assertRaises(ValueError):
            compare.paired(a, {1: b[1]})

    def test_report(self):
        with (study.ROOT / "targets.csv").open() as f:
            targets = list(csv.DictReader(f))
        groups = {s: {(t["dataset"], t["prompt"]): {
            i: row(str(s), s != 2) for i in range(int(t["tasks"]))} for t in targets}
            for s in compare.SIZES}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            compare.compare(groups, targets, path)
            def rows(name):
                with (path / name).open() as f:
                    return list(csv.DictReader(f))
            self.assertEqual(len(rows("paper.csv")), 45)
            self.assertEqual(len(rows("pairs.csv")), 45)
            self.assertEqual(len(rows("summary.csv")), 3)
            self.assertEqual(rows("overall.csv")[0]["n"], "2350")
            self.assertEqual(float(rows("pairs.csv")[0]["task_a_minus_b_pp"]), 100)
            self.assertAlmostEqual(float(rows("paper.csv")[0]["test_delta_pp"]), 20.2)
            self.assertIn("Test MAE", (path / "report.md").read_text())
            groups[4]["humaneval", "P_T"].pop(0)
            with self.assertRaises(ValueError):
                compare.compare(groups, targets, path)

    def test_explicit_drift_only(self):
        changes = [["apps", "4801", "P_CC"]]
        trials = [dict(batch_size=n, seconds=10, status="complete", changed_responses=c,
                       changed_blocks=c) for n, c in [(1, []), (2, changes)]]
        report = dict(sample_size=16, longest_input=1903, max_new_tokens=1024, environment={}, trials=trials)
        with self.assertRaises(ValueError):
            check.approve(report, 2, 1024, {})
        with patch("builtins.print"):
            check.approve(report, 2, 1024, {}, changes)
        trials[1]["changed_blocks"] = []
        with self.assertRaises(ValueError):
            check.approve(report, 2, 1024, {}, changes)

    def test_queue_preserves_paused_files(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ):
            root = Path(temp)
            active = root / "full"
            for folder, size in [("capacity", 1), ("paused-batch1", 1), ("full", 4)]:
                generate.save(root / folder / "manifest.json", {"batch_size": size})
            generate.save(root / "paused-batch1/example.json", "prior checkpoint")
            calls = []
            def fake_run(command, **kwargs):
                size = int(command[-1])
                calls.append(size)
                if size == 1:
                    self.assertEqual(json.loads((active / "example.json").read_bytes()), "prior checkpoint")
                generate.save(active / "manifest.json", {"batch_size": size})
            with patch.multiple(sequence, RUNS=root, ACTIVE=active), patch.object(sequence, "verify"), \
                    patch.object(sequence.monitor, "active", return_value=False), \
                    patch.object(sequence.subprocess, "run", side_effect=fake_run), patch("builtins.print"):
                sequence.run()
            self.assertEqual(calls, [4, 2, 1])
            self.assertEqual([sequence.size_of(root / d) for d in ("batch-4", "batch-2", "full")], calls)

    def test_collection(self):
        import tarfile
        from server import collect
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            archive = path / "rq11-comparisons.tar.gz"
            src = path / "stub"
            src.write_text("test data")
            with tarfile.open(archive, "w:gz") as tar:
                for name in collect.REPORTS:
                    tar.add(src, "comparison/" + name)
                tar.add(src, "../excluded")
            raw = path / "rq11-results-20261218T000000Z.tar.gz"
            raw.write_bytes(b"placeholder")
            result = "\n".join(f"{collect.sha(f)}  {f.name}" for f in (archive, raw))
            with patch.object(collect.subprocess, "check_output", return_value=result):
                self.assertTrue(collect.collect("test", [], path))
            self.assertEqual((path / "report.md").read_text(), "test data")
