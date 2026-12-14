"""Exercise the pr-tour command against Git repositories."""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import cli

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "pr-tour"
EXAMPLE_SHA = "91b56d743e9ef9462bdae37fc6fc31dce9f2e232"
EXAMPLE_RANGE = f"{EXAMPLE_SHA}^..{EXAMPLE_SHA}"

GIT_ENV = os.environ.copy()
GIT_ENV.update(
    {
        "GIT_AUTHOR_NAME": "Walkthrough Test",
        "GIT_AUTHOR_EMAIL": "walkthrough@example.com",
        "GIT_COMMITTER_NAME": "Walkthrough Test",
        "GIT_COMMITTER_EMAIL": "walkthrough@example.com",
    }
)


def statuses(payload):
    found = [("intro", ref) for ref in payload["introRefs"]]
    for section in payload["sections"]:
        found.extend((section["title"], ref) for ref in section["refs"])
    return found


class CliTests(unittest.TestCase):
    def test_macos_opens_html_with_the_system_open_command(self):
        html = REPO / "tour with spaces.html"
        with (
            patch.object(cli.sys, "platform", "darwin"),
            patch.object(cli.subprocess, "run") as run,
            patch.object(cli.webbrowser, "open") as browser_open,
        ):
            cli.open_browser(html)
        run.assert_called_once_with(["/usr/bin/open", str(html.resolve())], check=True)
        browser_open.assert_not_called()

    def test_help_lists_subcommands(self):
        help_result = subprocess.run([str(SCRIPT), "--help"], capture_output=True, text=True, check=True)
        bare_result = subprocess.run([str(SCRIPT)], capture_output=True, text=True, check=True)
        self.assertEqual(bare_result.stdout, help_result.stdout)
        self.assertEqual(bare_result.stderr, "")
        self.assertRegex(bare_result.stdout, r"(?m)^\s+render\s+Generate")
        self.assertRegex(bare_result.stdout, r"(?m)^\s+prompt\s+Print")

    def test_prompt_prints_markdown_from_another_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                ["pr-tour", "prompt"],
                cwd=tmp,
                env={**os.environ, "PATH": str(REPO) + os.pathsep + os.environ["PATH"]},
                capture_output=True,
                text=True,
                check=True,
            )
        self.assertEqual(result.stdout, (REPO / "WALKTHROUGH_PROMPT.md").read_text(encoding="utf-8"))
        self.assertEqual(result.stderr, "")

    def _git(self, repo, *args):
        subprocess.run(["git", "-C", str(repo), *args], check=True, env=GIT_ENV, capture_output=True, text=True)

    def _init_repo(self, repo: Path) -> None:
        self._git(repo, "init", "-b", "main")
        demo = repo / "src" / "Demo.java"
        demo.parent.mkdir(parents=True)
        demo.write_text("\n".join(f"line {number}" for number in range(1, 21)) + "\n", encoding="utf-8")
        (repo / "src" / "Gone.java").write_text("gone 1\ngone 2\n", encoding="utf-8")
        (repo / "src" / "OldName.java").write_text("alpha\nbeta\ngamma\ndelta\n", encoding="utf-8")
        self._git(repo, "add", ".")
        self._git(repo, "commit", "--no-gpg-sign", "-m", "init")
        self._git(repo, "switch", "-c", "feature/demo")
        lines = demo.read_text(encoding="utf-8").splitlines()
        lines[9] = "line 10 changed"
        demo.write_text("\n".join(lines) + "\n", encoding="utf-8")
        (repo / "src" / "Gone.java").unlink()
        self._git(repo, "mv", "src/OldName.java", "src/NewName.java")
        (repo / "src" / "NewName.java").write_text("alpha\nbeta\ngamma changed\ndelta\n", encoding="utf-8")
        self._git(repo, "add", "-A")
        self._git(repo, "commit", "--no-gpg-sign", "-m", "edit")

    def test_cli_resolves_and_warns(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._init_repo(repo)
            notes = repo / "notes.md"
            notes.write_text(
                "\n".join(
                    [
                        "# Demo change",
                        "",
                        "Nearby context is `src/Demo.java:11`.",
                        "",
                        "```",
                        "`src/Demo.java:999`",
                        "```",
                        "",
                        "## The edit",
                        "",
                        "`src/Demo.java:10`",
                        "",
                        "`src/Demo.java`",
                        "",
                        "## Not in the diff",
                        "",
                        "`src/Demo.java:1-2`",
                        "",
                        "`src/Demo.java:10-16`",
                        "",
                        "`src/Missing.java:4`",
                        "",
                        "`src/Gone.java:1`",
                        "",
                        "`src/OldName.java:3`",
                        "",
                        "## New name",
                        "",
                        "`src/NewName.java:3`",
                        "",
                        "## File summaries",
                        "",
                        "- `src/Demo.java` Clarifies the demo text.",
                        "- `src/Gone.java` Removes the obsolete demo.",
                        "- `src/NewName.java` Renames the sample.",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            out = repo / "out.html"
            proc = subprocess.run(
                [
                    str(SCRIPT),
                    "render",
                    "--repo",
                    str(repo),
                    "--range",
                    "HEAD^..HEAD",
                    "--walkthrough",
                    str(notes),
                    "--no-open",
                    "--out",
                    str(out),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("warning:", proc.stderr)
            self.assertIn("Missing.java", proc.stderr)
            self.assertIn("Gone.java", proc.stderr)
            html = out.read_text(encoding="utf-8")
            self.assertIn("diff2html@", html)
            match = re.search(r'<script type="application/json" id="walk-data">(.*?)</script>', html, re.DOTALL)
            self.assertIsNotNone(match)
            payload = json.loads(match.group(1))
            self.assertEqual(payload["outputFormat"], "line-by-line")
            self.assertEqual(len(payload["sections"]), 3)
            self.assertEqual(
                {file["old"] if file["deleted"] else file["new"]: file["summary"] for file in payload["files"]},
                {
                    "src/Demo.java": "Clarifies the demo text.",
                    "src/Gone.java": "Removes the obsolete demo.",
                    "src/NewName.java": "Renames the sample.",
                },
            )
            self.assertIn("line 10 changed", payload["diff"])
            intro = payload["introRefs"][0]
            self.assertEqual(intro["raw"], "src/Demo.java:11")
            self.assertEqual(intro["status"], "ok")
            flat = {ref["raw"]: ref for ref in payload["sections"][0]["refs"] + payload["sections"][1]["refs"] + payload["sections"][2]["refs"]}
            self.assertEqual(flat["src/Demo.java:10"]["status"], "ok")
            self.assertEqual(flat["src/Demo.java"]["jump"], "file")
            self.assertEqual(flat["src/Demo.java:1-2"]["status"], "outside")
            self.assertEqual(flat["src/Demo.java:10-16"]["status"], "partial")
            self.assertEqual(flat["src/Missing.java:4"]["status"], "missing-file")
            self.assertEqual(flat["src/Gone.java:1"]["status"], "deleted")
            self.assertEqual(flat["src/OldName.java:3"]["status"], "renamed")
            self.assertEqual(flat["src/NewName.java:3"]["status"], "ok")
            self.assertNotIn("999", [ref["raw"] for ref in flat.values()])

            side = subprocess.run(
                [
                    str(SCRIPT),
                    "render",
                    "--repo",
                    str(repo / "src"),
                    "--range",
                    "main...HEAD",
                    "--walkthrough",
                    str(notes),
                    "--side-by-side",
                    "--no-open",
                    "--out",
                    str(repo / "side.html"),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(side.returncode, 0, side.stderr)
            side_html = (repo / "side.html").read_text(encoding="utf-8")
            side_payload = json.loads(
                re.search(
                    r'<script type="application/json" id="walk-data">(.*?)</script>',
                    side_html,
                    re.DOTALL,
                ).group(1)
            )
            self.assertEqual(side_payload["outputFormat"], "side-by-side")
            self.assertEqual(side_payload["range"], "main...HEAD")
            self.assertEqual(side_payload["rangeLabel"], "main ... feature/demo")
            self.assertIn("src/Demo.java", [file["new"] for file in side_payload["files"]])

    def test_render_stack_keeps_each_diff_and_its_citations_together(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            self._init_repo(repo)
            self._git(repo, "switch", "-c", "feature/caller")
            demo = repo / "src" / "Demo.java"
            demo.write_text(demo.read_text().replace("line 10 changed", "line 10 changed again"))
            self._git(repo, "commit", "--no-gpg-sign", "-am", "next")

            first = repo / "first.md"
            second = repo / "second.md"
            header = repo / "welcome.md"
            first.write_text("# First\n\n## Parser change\n\n`src/Demo.java:10`\n")
            second.write_text("# Second\n\n## Parser change\n\n`src/Demo.java:10`\n")
            header.write_text('# A <welcome> & "tour"\n\nRead this first.\n\n[Other view](./other.html)\n')
            out = repo / "stack.html"
            command = [
                str(SCRIPT), "render", "--repo", str(repo), "--header", str(header), "--no-open", "--out", str(out),
                "--range", "main...feature/demo", "--walkthrough", str(first),
                "--range", "feature/demo...feature/caller",
            ]
            incomplete = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(incomplete.returncode, 2)
            self.assertIn("one --walkthrough for each --range", incomplete.stderr)
            self.assertFalse(out.exists())

            subprocess.run(command + ["--walkthrough", str(second)], capture_output=True, text=True, check=True)
            html = out.read_text(encoding="utf-8")
            self.assertIn("<title>A &lt;welcome&gt; &amp; &quot;tour&quot;</title>", html)
            self.assertIn('<meta name="description" content="Read this first.">', html)
            match = re.search(r'<script type="application/json" id="walk-data">(.*?)</script>', html, re.DOTALL)
            payload = json.loads(match.group(1))
            self.assertEqual(payload["header"], {
                "title": 'A <welcome> & "tour"',
                "markdown": "Read this first.\n\n[Other view](./other.html)",
            })
            first_tour, second_tour = payload["tours"]
            self.assertEqual([first_tour["title"], second_tour["title"]], ["First", "Second"])
            self.assertIn("+line 10 changed\n", first_tour["diff"])
            self.assertIn("+line 10 changed again\n", second_tour["diff"])
            self.assertNotEqual(first_tour["storageKey"], second_tour["storageKey"])
            for tour in (first_tour, second_tour):
                section = tour["sections"][0]
                self.assertEqual(section["id"], "parser-change")
                ref = section["refs"][0]
                self.assertEqual(ref["status"], "ok")
                self.assertEqual(tour["files"][ref["fileIndex"]]["new"], "src/Demo.java")

    def test_render_ranges_use_the_preceding_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("api", "web"):
                repo = root / name
                repo.mkdir()
                self._init_repo(repo)
                demo = repo / "src" / "Demo.java"
                demo.write_text(demo.read_text().replace("line 10 changed", f"line 10 in {name}"))
                self._git(repo, "commit", "--no-gpg-sign", "-am", name)
            (root / "notes.md").write_text("# Tour\n\n## Change\n\n`src/Demo.java:10`\n")
            command = [str(SCRIPT), "render", "--no-open", "--out", "tour.html"]
            subprocess.run(
                command + [
                    "--repo", "api",
                    "--range", "main...HEAD", "--walkthrough", "notes.md",
                    "--range", "main..HEAD", "--walkthrough", "notes.md",
                    "--repo", "web",
                    "--range", "main...HEAD", "--walkthrough", "notes.md",
                ],
                cwd=root, capture_output=True, text=True, check=True,
            )
            html = (root / "tour.html").read_text()
            match = re.search(r'<script type="application/json" id="walk-data">(.*?)</script>', html, re.DOTALL)
            tours = json.loads(match.group(1))["tours"]
            self.assertEqual(len(tours), 3)
            self.assertEqual(len({tour["storageKey"] for tour in tours}), 3)
            for tour, name in zip(tours, ("api", "api", "web")):
                self.assertIn(f"+line 10 in {name}\n", tour["diff"])
                self.assertTrue(tour["rangeLabel"].startswith(f"{name} · "))
                self.assertEqual(tour["warnings"], [])

    def test_repo_must_precede_range(self):
        result = subprocess.run(
            [str(SCRIPT), "render", "--range", "HEAD", "--walkthrough", "notes.md", "--repo", "."],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("place the first --repo before the first --range", result.stderr)

    def test_example_commit_resolves(self):
        probe = subprocess.run(
            ["git", "-C", str(REPO), "cat-file", "-e", f"{EXAMPLE_SHA}^{{commit}}"],
            capture_output=True,
            text=True,
        )
        if probe.returncode != 0:
            self.skipTest("example commit is not in this clone")
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "example.html"
            proc = subprocess.run(
                [
                    str(SCRIPT),
                    "render",
                    "--repo",
                    str(REPO),
                    "--range",
                    EXAMPLE_RANGE,
                    "--walkthrough",
                    str(REPO / "examples" / "mac-dock-icons.md"),
                    "--no-open",
                    "--out",
                    str(out),
                ],
                check=False,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertNotIn("warning:", proc.stderr)
            self.assertIn("0 warning", proc.stdout)
            html = out.read_text(encoding="utf-8")
            payload = json.loads(
                re.search(
                    r'<script type="application/json" id="walk-data">(.*?)</script>',
                    html,
                    re.DOTALL,
                ).group(1)
            )
            self.assertGreaterEqual(len(payload["sections"]), 5)
            for _title, ref in statuses(payload):
                self.assertEqual(ref["status"], "ok", ref)
                self.assertEqual(ref["jump"], "lines", ref)
                self.assertIsNone(ref["message"])


if __name__ == "__main__":
    unittest.main()
