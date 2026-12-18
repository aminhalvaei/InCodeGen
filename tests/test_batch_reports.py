import csv
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rq11 import generate, study
from server import batch_reports as reports, collect_batches as collector


class BatchReportsTests(unittest.TestCase):
    @unittest.skipUnless((study.DATA / study.SCRIPT).exists(), "prepare inputs first")
    def test_independent_publication_and_collection(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            root, scores, exports = (base / x for x in ("runs", "comparison", "exports"))
            local = base / "local"
            baseline = dict(model=study.MODEL, revision=study.MODEL_REV, study_revision=study.REV, batch_size=1)
            generate.save(root / "capacity/manifest.json", baseline)
            generate.save(scores / "evaluation.json",
                          dict(targets=reports.sha(study.ROOT / "targets.csv"), baseline=baseline))
            generate.save(root / "batch-4/manifest.json", dict(baseline, batch_size=4))
            for job in study.jobs(study.SIZES):
                name = generate.filename(job)
                path = root / "batch-4/responses" / name
                generate.save(path, dict(job, response="test"))
                cached = scores / "batch-4" / name
                result = dict(job, tests=["pass"], suite="pass", batch=4, numpy=False,
                              file_sha256=reports.sha(path))
                if job["dataset"] != "apps" or job["prompt"] != "P_IC":
                    generate.save(cached, result)
            self.assertFalse(reports.process(4, root, scores, exports))
            self.assertFalse(reports.process(2, root, scores, exports))
            dest = exports / "batch-4"
            self.assertTrue((dest / "responses.tar.gz.sha256").exists())
            self.assertFalse((dest / "evaluation.tar.gz.sha256").exists())
            for job in study.jobs(["apps"]):
                if job["prompt"] == "P_IC":
                    name = generate.filename(job)
                    path = root / "batch-4/responses" / name
                    generate.save(scores / "batch-4" / name, dict(job, tests=["pass"], suite="pass",
                                  batch=4, numpy=False, file_sha256=reports.sha(path)))
            self.assertTrue(reports.process(4, root, scores, exports))
            lines = "".join(f"exports/batch-4/{p.name} {p.read_text()}" for p in dest.glob("*.sha256"))
            def scp(cmd, **kwargs):
                shutil.copyfile(dest / cmd[-2].split("/")[-1], cmd[-1])
            with patch.object(collector.subprocess, "check_output", return_value=lines), \
                    patch.object(collector.subprocess, "run", side_effect=scp) as transfer:
                for _ in range(2):
                    self.assertFalse(collector.collect("test", [], local))
                self.assertEqual(transfer.call_count, 2)
            with (local / "batch-4/paper.csv").open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 15)
            self.assertAlmostEqual(float(rows[0]["test_delta_pp"]), 20.2)
            self.assertIn("Batch 4", (local / "batch-4/report.md").read_text())
