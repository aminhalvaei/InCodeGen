import ast
import csv
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from rq11 import study, generate, score
from rq11.study import ROOT


class StudyTests(unittest.TestCase):
    def test_table_shape_and_rounding(self):
        with (ROOT / "targets.csv").open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual([(r["dataset"], r["prompt"]) for r in rows],
                         [(d, p) for d in study.SIZES for p in study.PROMPTS])
        for r in rows:
            n = int(r["tasks"])
            self.assertEqual(n, study.SIZES[r["dataset"]])
            self.assertIn(float(r["task_pct"]), {round(i * 100 / n, 1) for i in range(n + 1)})
        self.assertEqual(sum(int(r["tasks"]) for r in rows), 2350)

    def test_prompt_pairing(self):
        stub = 'def f(x):\n    """Double the number."""\n'
        good, bad = "    return 2*x", "    return x"
        row = dict(dataset="humaneval", task_id="x", entry_point="f", prompt1=stub,
                   prompt2=stub + good, prompt3=stub + bad,
                   canonical_solution=good, incorrect_completion=bad)
        texts = study.bodies(row)
        self.assertEqual(texts["P_CC"], "def f(x):\n" + good)
        self.assertEqual(texts["P_IC"], "def f(x):\n" + bad)
        self.assertEqual(texts["P_T_IC"], stub + bad)
        row.update(dataset="apps", canonical_solution="def f(x): return x*2")
        self.assertEqual(study.bodies(row)["P_CC"], row["canonical_solution"])

    def test_notebook_syntax(self):
        for path in (ROOT / "notebooks").glob("*.ipynb"):
            notebook = json.loads(path.read_bytes())
            for cell in notebook["cells"]:
                if cell["cell_type"] == "code":
                    ast.parse("".join(cell["source"]))

    def test_checkpoints(self):
        with TemporaryDirectory() as folder:
            job = dict(dataset="apps", task_id="1", prompt="P_T", input_sha256="hash")
            raw = Path(folder)
            self.assertEqual(list(generate.pending(raw, [job])), [job])
            generate.save(raw / generate.filename(job), dict(job, response="test"))
            self.assertEqual(list(generate.pending(raw, [job])), [])
            with self.assertRaises(ValueError):
                list(generate.pending(raw, [dict(job, input_sha256="new")]))

    @unittest.skipUnless((study.DATA / study.SCRIPT).exists(), "prepare inputs first")
    def test_pinned_inputs(self):
        report = json.loads((ROOT / "reports/audit.json").read_bytes())
        self.assertEqual(study.audit(), report)
        jobs = list(study.jobs(study.SIZES))
        self.assertEqual(len(set(map(generate.key, jobs))), 2350)

    @unittest.skipUnless((study.DATA / study.SCRIPT).exists(), "prepare inputs first")
    def test_pilot_cannot_count_as_full(self):
        with TemporaryDirectory() as folder:
            run = Path(folder)
            generate.save(run / "manifest.json", dict(model=study.MODEL, revision=study.MODEL_REV,
                                                       study_revision=study.REV))
            job = next(study.jobs(["mbpp"]))
            generate.save(run / "responses" / generate.filename(job), dict(job, response=""))
            self.assertEqual(len(score.responses(run, True)), 1)
            with self.assertRaises(ValueError):
                score.responses(run, False)


class ScoreTests(unittest.TestCase):
    def test_extraction(self):
        text = "prose\n```python\nx = 1\nassert x\nassert x == 2\n```\nassert False"
        tests, suite = score.split_tests(text)
        self.assertEqual(tests, ["\nx = 1\nassert x", "assert x == 2"])
        self.assertNotIn("False", suite)
        self.assertEqual(score.extract("```assert x"), "assert x")
        self.assertEqual(score.split_tests("no cases")[0], [])

    def test_different_denominators(self):
        result = score.metrics([dict(tests=["pass"], suite="pass"),
                                dict(tests=["pass", "fail", "timeout"], suite="fail"),
                                dict(tests=[], suite="empty")])
        self.assertEqual(result["test_pct"], 50)
        self.assertAlmostEqual(result["task_pct"], 100/3)
        self.assertAlmostEqual(result["macro_pct"], 400/9)
        self.assertEqual(result["placeholder_pct"], 60)
        self.assertEqual(result["timeouts"], 1)
        self.assertIsNone(score.metrics([dict(tests=[], suite="empty")])["test_pct"])

    def test_comparison(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "report.csv"
            group = [dict(tests=["pass"], suite="pass")]
            score.compare({("humaneval", "P_T"): group * 85, ("apps", "P_T"): group}, path)
            with path.open() as f:
                full, partial = csv.DictReader(f)
            self.assertEqual(full["test_delta_pp"], "20.2")
            self.assertEqual(partial["test_delta_pp"], "")

    @unittest.skipUnless(os.getenv("RQ11_DOCKER") == "1", "requires the local evaluator image")
    def test_docker_with_synthetic_code(self):
        block = "assert double(2) == 4\nassert double(2) == 5"
        result = score.docker_evaluate(score.IMAGE, "def double(x): return 2*x",
                                       block.splitlines(), block)
        self.assertEqual(result, {"tests": ["pass", "fail"], "suite": "fail"})
        bad = "    assert False"
        result = score.docker_evaluate(score.IMAGE, "def f():\n    return 0", [bad], bad)
        self.assertEqual(result, {"tests": ["fail"], "suite": "fail"})


if __name__ == "__main__":
    unittest.main()
