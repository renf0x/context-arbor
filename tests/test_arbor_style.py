"""Unit tests for `arbor style`: Caveman terse output + Sepia-lite human prose linter."""

import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import arbor as ctx


def run(argv, stdin=""):
    out = io.StringIO()
    with mock.patch("sys.stdin", io.StringIO(stdin)), contextlib.redirect_stdout(out):
        code = ctx.main(argv)
    return code, out.getvalue()


class StyleCliTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)

    def test_defaults_are_off_and_hook_is_silent(self):
        code, out = run(["style", "status", "--json", "--path", str(self.root)])
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual((payload["terse"], payload["human"], payload["active"]), ("off", "off", False))
        code, hook_out = run(["style", "hook", "--path", str(self.root)])
        self.assertEqual((code, hook_out), (0, ""))

    def test_set_prompt_hook_and_reset(self):
        code, out = run(["style", "set", "--terse", "full", "--human", "docs",
                         "--lang", "ru", "--json", "--path", str(self.root)])
        self.assertEqual(code, 0)
        saved = json.loads(out)
        self.assertEqual((saved["terse"], saved["human"], saved["lang"], saved["active"]),
                         ("full", "docs", "ru", True))
        self.assertGreater(saved["est_tokens"], 0)

        code, prompt_out = run(["style", "prompt", "--json", "--path", str(self.root)])
        self.assertEqual(code, 0)
        pdata = json.loads(prompt_out)
        self.assertIn("сжатый (full)", pdata["prompt"])
        self.assertIn("sepia-lite/docs", pdata["prompt"])

        code, hook_out = run(["style", "hook", "--path", str(self.root)])
        self.assertEqual(code, 0)
        hdata = json.loads(hook_out)
        self.assertIn("[arbor style]", hdata["hookSpecificOutput"]["additionalContext"])

        code, _ = run(["style", "reset", "--path", str(self.root)])
        self.assertEqual(code, 0)
        _, after = run(["style", "hook", "--path", str(self.root)])
        self.assertEqual(after, "")

    def test_prompt_override_does_not_write_config(self):
        code, out = run(["style", "prompt", "--terse", "ultra", "--lang", "en",
                         "--json", "--path", str(self.root)])
        self.assertEqual(code, 0)
        self.assertIn("telegraphic", json.loads(out)["prompt"])
        self.assertFalse((self.root / ".arbor" / "config.json").exists())


class StyleCheckTest(unittest.TestCase):
    def test_clean_technical_prose_scores_low(self):
        sample = (
            "Fixed retry backoff in `sync.py:42`. "
            "Timeout dropped from 12s to 3s on 500 responses. "
            "Verified with `pytest tests/test_sync.py`."
        )
        report = ctx.analyze_prose_style(sample)
        self.assertEqual(report["verdict"], "clean")
        self.assertEqual(report["issues"], [])

    def test_code_blocks_are_ignored(self):
        sample = (
            "Updated handler.\n\n"
            "```python\n"
            "# Sure, I'd be happy to delve into this seamless robust solution.\n"
            "def run(): pass\n"
            "```\n"
        )
        report = ctx.analyze_prose_style(sample)
        self.assertEqual(report["slop_score"], 0)
        self.assertEqual(report["issues"], [])

    def test_detects_russian_and_english_ai_slop(self):
        ru = (
            "Конечно, с радостью помогу! Важно отметить, что это комплексное решение "
            "бесшовно интегрируется и играет ключевую роль. Надеюсь, это поможет!"
        )
        r_ru = ctx.analyze_prose_style(ru)
        self.assertGreaterEqual(r_ru["slop_score"], 40)
        kinds_ru = {i["kind"] for i in r_ru["issues"]}
        self.assertIn("opener", kinds_ru)
        self.assertIn("filler-note", kinds_ru)
        self.assertIn("hype", kinds_ru)
        self.assertIn("ceremony", kinds_ru)

        en = (
            "Great question! It's important to note that we can seamlessly leverage "
            "this robust solution. In conclusion, feel free to ask."
        )
        r_en = ctx.analyze_prose_style(en)
        self.assertGreaterEqual(r_en["slop_score"], 40)
        self.assertEqual(r_en["verdict"], "heavy-slop")

    def test_cli_check_stdin_and_text(self):
        code, out = run(["style", "check", "--text", "It is worth noting that this is pivotal.",
                         "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertGreater(data["slop_score"], 0)
        self.assertTrue(data["issues"])

        code, out_in = run(["style", "check", "--stdin"], "Simple fix in parser.py.")
        self.assertEqual(code, 0)
        self.assertIn("clean", out_in)


if __name__ == "__main__":
    unittest.main()
