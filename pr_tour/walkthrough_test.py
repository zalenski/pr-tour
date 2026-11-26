"""Check diff parsing and walkthrough citation resolution."""

import json
import unittest

from .diff import parse_unified_diff
from .render import build_payload


class ParseTests(unittest.TestCase):
    def test_review_fingerprints_follow_cited_hunks(self):
        diff = """diff --git a/demo.py b/demo.py
index aaa..bbb 100644
--- a/demo.py
+++ b/demo.py
@@ -1,2 +1,2 @@
 context
-old
+new
@@ -50 +50 @@
-before
+after
"""
        notes = """## First
`demo.py:1`
## Second
`demo.py:50`
## Both
`demo.py:1-50`
## File
`demo.py`
"""

        def fingerprints(patch, layout="line-by-line"):
            payload = build_payload(patch, notes, "main...HEAD", layout)
            return {section["title"]: section["reviewFingerprint"] for section in payload["sections"]}

        original = fingerprints(diff)
        self.assertEqual(original, fingerprints(diff, "side-by-side"))
        for old, new in [("-old", "-older"), ("+new", "+newer"), (" context", " other")]:
            with self.subTest(change=new):
                changed = fingerprints(diff.replace(old, new).replace("aaa..bbb", "aaa..ccc"))
                self.assertEqual(original["Second"], changed["Second"])
                for title in ["First", "Both", "File"]:
                    self.assertNotEqual(original[title], changed[title])
        missing = fingerprints(diff.split("@@ -50")[0])
        self.assertNotEqual(original["Second"], missing["Second"])
        self.assertEqual(original["First"], missing["First"])

    def test_hunk_lines_context_and_additions(self):
        diff = "\n".join(
            [
                "diff --git a/src/A.java b/src/A.java",
                "index 111..222 100644",
                "--- a/src/A.java",
                "+++ b/src/A.java",
                "@@ -10,3 +10,4 @@ class A {",
                " same",
                "-old",
                "+new1",
                "+new2",
                " same2",
                "",
            ]
        )
        files = parse_unified_diff(diff)
        self.assertEqual(files[0]["new_lines"], {10, 11, 12, 13})

    def test_unquoted_paths_with_spaces(self):
        diff = """diff --git a/src/my file.txt b/src/my file.txt
--- a/src/my file.txt
+++ b/src/my file.txt
@@ -1 +1 @@
-old
+new
diff --git a/src/old name.txt b/src/new name.txt
similarity index 100%
rename from src/old name.txt
rename to src/new name.txt
"""
        files = parse_unified_diff(diff)
        self.assertEqual(
            [(file["old"], file["new"]) for file in files],
            [("src/my file.txt", "src/my file.txt"), ("src/old name.txt", "src/new name.txt")],
        )

    def test_quoted_and_escaped_paths(self):
        diff = "\n".join(
            [
                r'diff --git "a/dir/my file.txt" "b/dir/my file.txt"',
                r'--- "a/dir/my file.txt"',
                r'+++ "b/dir/my file.txt"',
                "@@ -1 +1 @@",
                "-a",
                "+b",
                r'diff --git "a/caf\303\251.txt" "b/caf\303\251.txt"',
                r'--- "a/caf\303\251.txt"',
                r'+++ "b/caf\303\251.txt"',
                "@@ -1 +1 @@",
                "-a",
                "+b",
                "",
            ]
        )
        files = parse_unified_diff(diff)
        self.assertEqual([item["new"] for item in files], ["dir/my file.txt", "café.txt"])
        self.assertEqual(files[0]["new_lines"], {1})

    def test_binary_deleted_and_rename(self):
        diff = "\n".join(
            [
                "diff --git a/img/a.png b/img/a.png",
                "index 111..222 100644",
                "Binary files a/img/a.png and b/img/a.png differ",
                "diff --git a/src/Gone.java b/src/Gone.java",
                "deleted file mode 100644",
                "--- a/src/Gone.java",
                "+++ /dev/null",
                "@@ -1,2 +0,0 @@",
                "-a",
                "-b",
                "diff --git a/src/Old.java b/src/New.java",
                "similarity index 90",
                "rename from src/Old.java",
                "rename to src/New.java",
                "--- a/src/Old.java",
                "+++ b/src/New.java",
                "@@ -1,3 +1,3 @@",
                " same",
                "-old",
                "+new",
                " tail",
                "",
            ]
        )
        markdown = "\n".join(
            [
                "# Sample",
                "",
                "```",
                "`src/New.java:99`",
                "```",
                "",
                "See **`src/New.java:2`** in bold.",
                "",
                "## Files",
                "",
                "`img/a.png:1`",
                "`src/Gone.java:1`",
                "`src/Old.java:2`",
                "`src/New.java:2`",
                "`src/Missing.java:3-1`",
                "`src/New.java`",
                "",
            ]
        )
        payload = build_payload(diff, markdown, "HEAD^..HEAD", "side-by-side")
        intro = payload["introRefs"]
        self.assertEqual([ref["raw"] for ref in intro], ["src/New.java:2"])
        self.assertEqual(intro[0]["status"], "ok")
        section = {ref["raw"]: ref for ref in payload["sections"][0]["refs"]}
        self.assertEqual(section["img/a.png:1"]["status"], "binary")
        self.assertEqual(section["src/Gone.java:1"]["status"], "deleted")
        self.assertEqual(section["src/Old.java:2"]["status"], "renamed")
        self.assertEqual(section["src/Old.java:2"]["jump"], "lines")
        self.assertIn("src/New.java", section["src/Old.java:2"]["message"])
        self.assertEqual(section["src/New.java:2"]["status"], "ok")
        self.assertEqual(section["src/Missing.java:3-1"]["status"], "bad-range")
        self.assertEqual(section["src/New.java"]["status"], "file")
        self.assertEqual(section["src/New.java"]["jump"], "file")
        self.assertTrue(all("99" not in ref["raw"] for ref in payload["sections"][0]["refs"]))
        self.assertNotIn("`src/New.java:99`", json.dumps(payload["sections"]))

    def test_partial_and_outside(self):
        diff = "\n".join(
            [
                "diff --git a/src/A.java b/src/A.java",
                "--- a/src/A.java",
                "+++ b/src/A.java",
                "@@ -10,3 +10,4 @@",
                " same",
                "-old",
                "+new1",
                "+new2",
                " same2",
                "",
            ]
        )
        markdown = "## Change\n\n`src/A.java:11-12`\n\n`src/A.java:1-2`\n\n`src/A.java:10-14`\n"
        payload = build_payload(diff, markdown, "A..B", "side-by-side")
        refs = {ref["raw"]: ref for ref in payload["sections"][0]["refs"]}
        self.assertEqual(refs["src/A.java:11-12"]["status"], "ok")
        self.assertIsNone(refs["src/A.java:11-12"]["message"])
        self.assertEqual(refs["src/A.java:1-2"]["status"], "outside")
        self.assertEqual(refs["src/A.java:1-2"]["jump"], "none")
        self.assertEqual(refs["src/A.java:10-14"]["status"], "partial")
        self.assertEqual(refs["src/A.java:10-14"]["jump"], "lines")
        self.assertIn("14", refs["src/A.java:10-14"]["message"])


if __name__ == "__main__":
    unittest.main()
