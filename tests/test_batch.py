import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from rq11 import batch, generate, study


def items():
    return [(dict(dataset="apps", task_id=str(n), prompt="P_T", input_sha256=str(n)),
             list(range(n))) for n in (1, 4, 2, 3, 5)]


class BatchTests(unittest.TestCase):
    def test_padding_and_eos(self):
        self.assertEqual(batch.trim([1, 2, 7, 7], 7), [1, 2, 7])
        self.assertEqual(batch.trim([7, 7], 7), [7])
        self.assertEqual(batch.trim([1, 2], 7), [1, 2])

    def test_fixed_batch_resume(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            first, second, last = batch.batches(items(), 2)
            self.assertEqual([len(x[1]) for x in first], [5, 4])
            self.assertEqual(len(last), 1)
            for i, (job, _) in enumerate(first):
                generate.save(root / "responses" / generate.filename(job), dict(job, response="ok"))
                remaining = list(batch.remaining(root, items(), 2, 1))
                self.assertEqual(remaining, [first if i == 0 else second])
            self.assertEqual(list(batch.remaining(root, items(), 2, None)), [second, last])

    def test_manifest(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            batch.manifest(root, {"batch_size": 2})
            batch.manifest(root, {"batch_size": 2})
            with self.assertRaises(ValueError):
                batch.manifest(root, {"batch_size": 4})

    @unittest.skipUnless((study.DATA / study.SCRIPT).exists(), "prepare inputs first")
    def test_sample(self):
        jobs = list(study.jobs(study.SIZES))
        samples = batch.sample([(job, [1]) for job in jobs[:-1]] + [(jobs[-1], [1, 2])])
        self.assertEqual(len(samples), 16)
        self.assertEqual(samples[-1][0], jobs[-1])

    @unittest.skipUnless(os.getenv("RQ11_TORCH") == "1", "requires optional PyTorch and Transformers")
    def test_cpu_generation(self):
        import torch
        from tokenizers import Tokenizer
        from tokenizers.models import WordLevel
        from transformers import LlamaConfig, LlamaForCausalLM, PreTrainedTokenizerFast

        torch.manual_seed(42)
        tokenizer = PreTrainedTokenizerFast(
            tokenizer_object=Tokenizer(WordLevel({str(n): n for n in range(32)})),
            pad_token="31", eos_token="31", padding_side="left",
            model_input_names=["input_ids", "attention_mask"])
        cfg = LlamaConfig(vocab_size=32, hidden_size=32, intermediate_size=64,
                          num_hidden_layers=1, num_attention_heads=2, num_key_value_heads=2,
                          eos_token_id=31, max_position_embeddings=32)
        model = LlamaForCausalLM(cfg).eval()
        group = items()
        actual = batch.decode(model, tokenizer, group, 6, device="cpu")
        single = [batch.decode(model, tokenizer, [pair], 6, device="cpu")[0] for pair in group]
        self.assertEqual(actual, single)
        self.assertTrue(all(1 <= len(tokens) <= 6 for tokens in actual))
        with self.assertRaises(ValueError):
            batch.decode(model, tokenizer, group, 30, device="cpu")

    def test_benchmark_flags_output_drift(self):
        fake_torch = type("FakeTorch", (), {"cuda": type("Cuda", (), {"OutOfMemoryError": MemoryError})})

        def fake_infer(model, tokenizer, group, limit):
            if len(group) > 2:
                raise MemoryError
            return [dict(j, seconds=0.5, output_tokens=4, peak_allocated_bytes=100,
                         response="assert x" if len(group) == 1 else "assert y") for j, _ in group]

        with TemporaryDirectory() as folder, patch.dict("sys.modules", torch=fake_torch), \
                patch.object(batch, "sample", side_effect=lambda x: x), \
                patch.object(batch, "infer", side_effect=fake_infer), \
                patch.object(batch.gc, "collect"), patch.object(fake_torch.cuda, "empty_cache", create=True), \
                patch("builtins.print"):
            batch.benchmark(Path(folder), None, None, items(), [2, 4], 4, {})
            report = json.loads((Path(folder) / "benchmark.json").read_bytes())
            base, trial, oom = report["trials"]
            self.assertEqual(base["changed_blocks"], [])
            self.assertEqual(len(trial["changed_blocks"]), 4)
            self.assertEqual(oom["status"], "out_of_memory")
