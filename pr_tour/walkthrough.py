"""Read sections and citations from walkthrough Markdown."""

from __future__ import annotations

import re


_LOCATION_RE = re.compile(r"^(?P<path>.+?):(?P<start>\d+)(?:-(?P<end>\d+))?$")
_FENCE_RE = re.compile(r"^ {0,3}```")
_H1_RE = re.compile(r"^ {0,3}#\s+(.*)$")
_H2_RE = re.compile(r"^ {0,3}##\s+(.*)$")
_CODE_SPAN_RE = re.compile(r"`([^`]+)`")
_FILE_SUMMARY_RE = re.compile(r"-\s+`([^`]+)`\s+(\S.*)")
_TRAILING_HASHES_RE = re.compile(r"\s+#+\s*$")


def _looks_like_location(path: str) -> bool:
    if not path or path != path.strip():
        return False
    if "://" in path:
        return False
    if "/" not in path and "." not in path:
        return False
    return True


def _blank_ref(raw: str, path: str, start: int | None, end: int | None) -> dict:
    return {
        "raw": raw,
        "path": path,
        "start": start,
        "end": end,
        "fileIndex": None,
        "status": "unresolved",
        "jump": "none",
        "message": None,
    }


def classify_span(content: str, paths: set[str]) -> dict | None:
    """Return a reference when a code span cites a file or a new-side range."""
    text = content.strip()
    match = _LOCATION_RE.match(text)
    if match:
        path = match.group("path").strip()
        if _looks_like_location(path):
            start = int(match.group("start"))
            end = int(match.group("end")) if match.group("end") else start
            return _blank_ref(text, path, start, end)
    if text in paths:
        return _blank_ref(text, text, None, None)
    return None


def iter_code_spans(markdown: str) -> list[str]:
    spans: list[str] = []
    in_fence = False
    for line in markdown.split("\n"):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        for match in _CODE_SPAN_RE.finditer(line):
            spans.append(match.group(1))
    return spans


def extract_refs(markdown: str, paths: set[str]) -> list[dict]:
    refs: list[dict] = []
    for span in iter_code_spans(markdown):
        ref = classify_span(span, paths)
        if ref is not None:
            refs.append(ref)
    return refs


def _slugify(text: str) -> str:
    slug = text.lower().replace("`", "")
    slug = re.sub(r"[^a-z0-9]+", "-", slug).strip("-")
    return slug[:60] or "section"


def parse_header(markdown: str) -> dict[str, str]:
    text = markdown.lstrip("\ufeff").strip()
    first_line, _, body = text.partition("\n")
    heading = _H1_RE.match(first_line)
    if heading:
        return {
            "title": _TRAILING_HASHES_RE.sub("", heading.group(1).strip()),
            "markdown": body.strip(),
        }
    return {"title": "", "markdown": text}


def parse_walkthrough(markdown: str, paths: set[str]) -> dict:
    text = markdown.replace("\r\n", "\n").replace("\r", "\n")
    if text.startswith("\ufeff"):
        text = text[1:]
    lines = text.split("\n")
    title: str | None = None
    title_index: int | None = None
    section_at: list[tuple[int, str]] = []
    in_fence = False
    for index, line in enumerate(lines):
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if title is None and not section_at:
            heading = _H1_RE.match(line)
            if heading and not line.lstrip().startswith("##"):
                title = heading.group(1).strip()
                title_index = index
                continue
        heading = _H2_RE.match(line)
        if heading:
            name = _TRAILING_HASHES_RE.sub("", heading.group(1).strip())
            section_at.append((index, name))
    if title_index is None:
        intro_lines = lines[: section_at[0][0]] if section_at else lines
    else:
        intro_lines = lines[:title_index] + lines[title_index + 1 : (section_at[0][0] if section_at else len(lines))]
    intro = "\n".join(intro_lines).strip("\n")
    used: set[str] = set()
    sections: list[dict] = []
    file_summaries: dict[str, str] = {}
    for position, (start, name) in enumerate(section_at):
        end = section_at[position + 1][0] if position + 1 < len(section_at) else len(lines)
        body = "\n".join(lines[start + 1 : end]).strip("\n")
        if name == "File summaries":
            entries = [_FILE_SUMMARY_RE.fullmatch(line.strip()) for line in body.splitlines() if line.strip()]
            if entries and all(entries):
                for entry in entries:
                    path, summary = entry.groups()
                    if path in paths:
                        file_summaries[path] = summary
                continue
        base = _slugify(name)
        slug = base
        suffix = 2
        while slug in used:
            slug = f"{base}-{suffix}"
            suffix += 1
        used.add(slug)
        sections.append(
            {
                "id": slug,
                "title": name,
                "markdown": body,
                "refs": extract_refs(body, paths),
            }
        )
    return {
        "title": title or "Diff walkthrough",
        "intro": intro,
        "introRefs": extract_refs(intro, paths),
        "fileSummaries": file_summaries,
        "sections": sections,
    }
