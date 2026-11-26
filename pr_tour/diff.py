"""Parse unified Git diffs and their file paths and hunks."""

from __future__ import annotations

import hashlib
import io
import re


_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(?P<start>\d+)(?:,(?P<count>\d+))? @@")


def _parse_git_path_token(text: str, index: int) -> tuple[str, int]:
    """Read one path from a git diff header, honoring C-style quotes."""
    if index >= len(text):
        return "", index
    if text[index] != '"':
        end = index
        while end < len(text) and text[end] != " ":
            end += 1
        return text[index:end], end
    data = bytearray()
    cursor = index + 1
    while cursor < len(text):
        char = text[cursor]
        if char == '"':
            return data.decode("utf-8", "surrogateescape"), cursor + 1
        if char == "\\" and cursor + 1 < len(text):
            nxt = text[cursor + 1]
            if nxt in "01234567":
                digits = ""
                digit_at = cursor + 1
                while digit_at < len(text) and len(digits) < 3 and text[digit_at] in "01234567":
                    digits += text[digit_at]
                    digit_at += 1
                data.append(int(digits, 8))
                cursor = digit_at
                continue
            simple = {
                "n": 10,
                "t": 9,
                "r": 13,
                "\\": 92,
                '"': 34,
                "a": 7,
                "b": 8,
                "f": 12,
                "v": 11,
            }
            if nxt in simple:
                data.append(simple[nxt])
                cursor += 2
                continue
        data.extend(char.encode("utf-8"))
        cursor += 1
    return data.decode("utf-8", "surrogateescape"), cursor


def _strip_ab_prefix(path: str) -> str:
    if path == "/dev/null":
        return path
    if path.startswith("a/") or path.startswith("b/"):
        return path[2:]
    return path


def _split_diff_paths(line: str) -> tuple[str, str] | None:
    if line.startswith("diff --cc ") or line.startswith("diff --combined "):
        rest = line.split(" ", 2)[2]
        token = _parse_git_path_token(rest, 0)[0] if rest.startswith('"') else rest
        path = _strip_ab_prefix(token)
        return path, path
    if not line.startswith("diff --git "):
        return None
    rest = line[len("diff --git ") :]
    # Git leaves spaces unquoted. A same-path header splits exactly in the middle.
    midpoint = len(rest) // 2
    if rest.startswith("a/") and rest[midpoint:midpoint + 3] == " b/":
        old, new = rest[:midpoint], rest[midpoint + 1:]
        if old[2:] == new[2:]:
            return old[2:], new[2:]
    old, index = _parse_git_path_token(rest, 0)
    if index < len(rest) and rest[index] == " ":
        index += 1
    new, _ = _parse_git_path_token(rest, index)
    return _strip_ab_prefix(old), _strip_ab_prefix(new)


def _parse_file_header_path(line: str) -> str:
    rest = line[4:].split("\t", 1)[0]
    token = _parse_git_path_token(rest, 0)[0] if rest.startswith('"') else rest
    return _strip_ab_prefix(token)


def parse_unified_diff(diff_text: str) -> list[dict]:
    """Return one record per file in a unified diff.

    ``new_lines`` is the set of new-side line numbers that appear as additions
    or as context. Those are the lines a walkthrough is allowed to cite.
    """
    files: list[dict] = []
    current: dict | None = None
    new_line: int | None = None

    def start_file(old: str, new: str, combined: bool) -> None:
        nonlocal current, new_line
        current = {
            "old": old,
            "new": new,
            "new_lines": set(),
            "binary": False,
            "deleted": False,
            "combined": combined,
            "patch_hash": hashlib.sha256(),
            "hunks": [],
        }
        files.append(current)
        new_line = None

    for patch_line in io.StringIO(diff_text):
        line = patch_line.rstrip("\n")
        paths = _split_diff_paths(line)
        if paths is not None:
            start_file(paths[0], paths[1], line.startswith("diff --cc ") or line.startswith("diff --combined "))
        if current is None:
            continue
        encoded = patch_line.encode("utf-8")
        current["patch_hash"].update(encoded)
        if line.startswith("deleted file mode"):
            current["deleted"] = True
            continue
        if line.startswith("Binary files ") or line.startswith("GIT binary patch"):
            current["binary"] = True
            new_line = None
            continue
        if current["binary"]:
            continue
        if new_line is None and line.startswith(("rename from ", "rename to ", "copy from ", "copy to ")):
            _, direction, path = line.split(" ", 2)
            if path.startswith('"'):
                path, _ = _parse_git_path_token(path, 0)
            current["old" if direction == "from" else "new"] = path
            continue
        if new_line is None and line.startswith("--- "):
            current["old"] = _parse_file_header_path(line)
            continue
        if new_line is None and line.startswith("+++ "):
            current["new"] = _parse_file_header_path(line)
            if current["new"] == "/dev/null":
                current["deleted"] = True
            continue
        if line.startswith("@@@"):
            current["combined"] = True
            new_line = None
            continue
        hunk = _HUNK_RE.match(line)
        if hunk:
            new_line = int(hunk.group("start"))
            end = new_line + int(hunk.group("count") or 1) - 1
            heading = line[hunk.end():] + "\n"
            current["hunks"].append((new_line, end, hashlib.sha256(heading.encode("utf-8"))))
            continue
        if new_line is None or current["combined"]:
            continue
        current["hunks"][-1][2].update(encoded)
        if line.startswith("\\"):
            continue
        if line.startswith("+"):
            current["new_lines"].add(new_line)
            new_line += 1
            continue
        if line.startswith("-"):
            continue
        if line.startswith(" "):
            current["new_lines"].add(new_line)
            new_line += 1
    return files


def known_paths(files: list[dict]) -> set[str]:
    paths: set[str] = set()
    for file in files:
        if file["new"] and file["new"] != "/dev/null":
            paths.add(file["new"])
        if file["old"] and file["old"] != "/dev/null":
            paths.add(file["old"])
    return paths
