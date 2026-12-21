"""Unit tests for v0.6 additions: SQLite FTS5 cache, temporal windows / superseded filter,
provenance stamps, CLI output compression, and `.arbor/scratch/` offload."""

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


class TemporalAndFtsTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        with contextlib.redirect_stdout(io.StringIO()):
            ctx.main(["memory", "init", str(self.root)])

    def test_superseded_and_expired_entries_are_hidden_by_default(self):
        (self.root / "memory" / "decisions.md").write_text(
            "# Decisions\n\n"
            "## DEC-20260901-001 Use Graphiti for graph memory\n\n"
            "- Status: active\n"
            "- Date: 2026-09-01\n"
            "- Decision: Adopt Graphiti.\n\n"
            "## DEC-20261001-002 Use flat Markdown vault\n\n"
            "- Status: active\n"
            "- Date: 2026-10-01\n"
            "- Decision: Flat Markdown with Relations.\n"
            "- Relations: supersedes:DEC-20260901-001\n\n"
            "## DEC-20260801-003 Temporary alpha flag\n\n"
            "- Status: active\n"
            "- Date: 2026-08-01\n"
            "- Valid-Until: 2026-09-01\n"
            "- Decision: Alpha flag for testing.\n",
            encoding="utf-8",
        )
        # Lexical retrieval hides superseded and expired entries
        hits = ctx._retrieve(self.root, "Graphiti alpha Markdown", 10, True)
        headings = [h for _, _, h, _ in hits]
        self.assertTrue(any("DEC-20261001-002" in h for h in headings))
        self.assertFalse(any("DEC-20260901-001" in h for h in headings))
        self.assertFalse(any("DEC-20260801-003" in h for h in headings))

        # Historical view (--as-of) brings back DEC-20260901-001 and DEC-20260801-003
        past_hits = ctx._retrieve(self.root, "Graphiti alpha", 10, True, as_of="2026-09-01")
        past_headings = [h for _, _, h, _ in past_hits]
        self.assertTrue(any("DEC-20260901-001" in h for h in past_headings))
        self.assertTrue(any("DEC-20260801-003" in h for h in past_headings))

        # Build SQLite FTS5 cache and confirm the exact same filtering
        if ctx._fts5_available():
            code, out = run(["memory", "index", "--json", "--path", str(self.root)])
            self.assertEqual(code, 0)
            idx = json.loads(out)
            self.assertEqual(idx["backend"], "fts5")
            code, qout = run(["memory", "query", "Graphiti Markdown", "--json", "--path", str(self.root)])
            self.assertEqual(code, 0)
            q = json.loads(qout)
            self.assertEqual(q["backend"], "fts5")
            q_headings = [h["heading"] for h in q["hits"]]
            self.assertTrue(any("DEC-20261001-002" in h for h in q_headings))
            self.assertFalse(any("DEC-20260901-001" in h for h in q_headings))

            code, qall = run(["memory", "query", "Graphiti", "--include-superseded",
                              "--json", "--path", str(self.root)])
            self.assertEqual(code, 0)
            self.assertTrue(any("DEC-20260901-001" in h["heading"] for h in json.loads(qall)["hits"]))

    def test_memory_add_valid_until_and_provenance(self):
        code, out = run([
            "memory", "add", "--type", "KNW", "--title", "Temp API cap",
            "--valid-until", "2027-01-15", "--provenance",
            "--field", "Fact=Rate limit is 100 rps", "--json", "--path", str(self.root),
        ])
        self.assertEqual(code, 0)
        entry = json.loads(out)
        self.assertEqual(entry["fields"]["Valid-Until"], "2027-01-15")


class CompressAndScratchTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)

    def test_compress_strips_ansi_noise_and_keeps_errors(self):
        raw = "\n".join([
            "\x1b[32mtests/test_a.py::test_1 PASSED [ 10%]\x1b[0m",
            "\x1b[32mtests/test_a.py::test_2 PASSED [ 20%]\x1b[0m",
            "downloading package foo",
            "same line",
            "same line",
            "same line",
            "FAILED tests/test_b.py::test_boom - AssertionError: expected 1 got 2",
        ])
        out, stats = ctx.compress_cli_output(raw, max_lines=50, max_chars=4000)
        self.assertNotIn("\x1b[", out)
        self.assertNotIn("PASSED", out)
        self.assertNotIn("downloading package", out)
        self.assertIn("FAILED tests/test_b.py::test_boom", out)
        self.assertIn("repeated 2 more times", out)
        self.assertGreater(stats["saved_pct"], 0)

    def test_compress_stashes_large_json_and_scratch_commands_work(self):
        big = json.dumps({"users": [{"id": i, "name": f"u{i}"} for i in range(400)]})
        code, out = run([
            "compress", "--stash-above", "500", "--label", "users",
            "--json", "--path", str(self.root),
        ], stdin=big)
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertIsNotNone(payload["stashed"])
        self.assertIn("json object", payload["schema"])
        name = Path(payload["stashed"]).name

        code, lout = run(["scratch", "list", "--json", "--path", str(self.root)])
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(lout)["files"]), 1)

        code, sout = run(["scratch", "show", name, "--start", "1", "--lines", "3",
                          "--path", str(self.root)])
        self.assertEqual(code, 0)
        self.assertIn("users", sout)

        code, cout = run(["scratch", "clean", "--all", "--json", "--path", str(self.root)])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(cout)["removed"], 1)

    def test_compress_skips_footer_on_short_clean_output(self):
        code, out = run(["compress", "--path", str(self.root)], stdin="built in 364ms\n")
        self.assertEqual(code, 0)
        self.assertIn("built in 364ms", out)
        self.assertNotIn("[arbor compress]", out)

    def test_compress_resolves_command_via_which(self):
        fake = mock.Mock(stdout="ok\n", stderr="", returncode=0)
        with mock.patch("arbor.shutil.which", return_value="/bin/npm.cmd") as m_which, \
                mock.patch("arbor.subprocess.run", return_value=fake) as m_run:
            code, out = run(["compress", "--path", str(self.root), "--", "npm", "run", "build"])
        self.assertEqual(code, 0)
        m_which.assert_called_once_with("npm")
        self.assertEqual(m_run.call_args[0][0], ["/bin/npm.cmd", "run", "build"])
        self.assertEqual(m_run.call_args.kwargs.get("cwd"), str(self.root.resolve()))
        self.assertIn("ok", out)

    def test_compress_rewrite_allowlist_and_safety(self):
        self.assertEqual(ctx._rewrite_noisy_bash("pytest -q"), "python arbor.py compress -- pytest -q")
        self.assertEqual(ctx._rewrite_noisy_bash("npm run build"), "python arbor.py compress -- npm run build")
        self.assertEqual(ctx._rewrite_noisy_bash("git status"), "python arbor.py compress -- git status")
        self.assertIsNone(ctx._rewrite_noisy_bash("git status -s"))
        self.assertIsNone(ctx._rewrite_noisy_bash("pytest -q | head -n 20"))
        self.assertIsNone(ctx._rewrite_noisy_bash("npm test && echo done"))
        self.assertIsNone(ctx._rewrite_noisy_bash("python arbor.py compress -- pytest"))
        self.assertIsNone(ctx._rewrite_noisy_bash("ls -la"))
        with mock.patch("arbor.shutil.which", return_value="/usr/local/bin/rtk"):
            self.assertEqual(ctx._rewrite_noisy_bash("git diff", backend="auto"), "rtk git diff")
            self.assertEqual(ctx._rewrite_noisy_bash("git diff", backend="arbor"),
                             "python arbor.py compress -- git diff")

    def test_compress_on_hook_and_off(self):
        code, _ = run(["compress", "on", "--path", str(self.root)])
        self.assertEqual(code, 0)
        settings = json.loads((self.root / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
        self.assertEqual(len(settings["hooks"]["PreToolUse"]), 1)
        self.assertEqual(settings["hooks"]["PreToolUse"][0]["matcher"], "Bash")

        event = json.dumps({"tool_name": "Bash", "tool_input": {"command": "pytest tests/"}})
        code, out = run(["compress", "hook", "--path", str(self.root)], stdin=event)
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["hookSpecificOutput"]["updatedInput"]["command"],
                         "python arbor.py compress -- pytest tests/")

        code, _ = run(["compress", "off", "--path", str(self.root)])
        self.assertEqual(code, 0)
        _, silent = run(["compress", "hook", "--path", str(self.root)], stdin=event)
        self.assertEqual(silent, "")


class BraceBlockEndTest(unittest.TestCase):
    def test_jsx_ignores_braces_in_strings_and_comments(self):
        lines = [
            "export function Card({ title }) {",
            "  const txt = '{ not a block }';",
            "  // comment with }",
            "  /* block } comment */",
            "  return (",
            "    <div>{title}</div>",
            "  );",
            "}",
            "export function Other() { return null; }",
        ]
        self.assertEqual(ctx._brace_block_end(lines, 0), 8)
        self.assertEqual(ctx._brace_block_end(lines, 8), 9)

    def test_go_and_rust_regex_symbols_get_exact_bounds(self):
        go_lines = [
            "func Serve(",
            "  w http.ResponseWriter,",
            ") {",
            "  if true {",
            "    return",
            "  }",
            "}",
            "func Next() {}",
        ]
        syms = ctx._regex_symbols("go", go_lines)
        self.assertEqual([(s["n"], s["l"], s["e"]) for s in syms], [("Serve", 1, 7), ("Next", 8, 8)])

        rs_lines = [
            "pub async fn fetch(",
            "    url: &str,",
            ") -> Result<(), ()> {",
            "    Ok(())",
            "}",
            "pub fn helper() {}",
        ]
        rs = ctx._regex_symbols("rust", rs_lines)
        self.assertEqual([(s["n"], s["l"], s["e"]) for s in rs], [("fetch", 1, 5), ("helper", 6, 6)])


if __name__ == "__main__":
    unittest.main()
