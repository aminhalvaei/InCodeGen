import unittest

from rq11.pilot import check_value, inspect_assertion, leading_block


class PilotTests(unittest.TestCase):
    def test_examples(self):
        self.assertFalse(check_value("humaneval", [1, 2], 1))
        self.assertTrue(check_value("humaneval", [1, 1], 0.1))
        self.assertEqual(check_value("mbpp", (3, 3), (3, 4)), (3,))
        self.assertEqual(check_value("apps", 3, [2, 1, 3, 4]), (2, [2, 3]))

    def test_classification(self):
        for text, expected in [
            ("assert set(f((1,2), (2,3))) == set((2,))", "agree"),
            ("assert f((1,), (1,)) == ()", "disagree"),
            ("assert other(1,2) == 4", "other_function"),
            ("assert f(1,2) ==", "syntax"),
            ("assert f(unknown(), (1,)) == ()", "unsupported"),
            ("assert f((), ()) == unknown()", "unsupported"),
        ]:
            self.assertEqual(inspect_assertion(text, "mbpp", "f"), expected)

    def test_diagnostic_preserves_partial_assertions(self):
        self.assertEqual(leading_block("\nassert a\nassert b ==\n\nmore"), "assert a\nassert b ==")
        self.assertEqual(leading_block("other\nassert a"), "other\nassert a")
