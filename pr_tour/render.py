"""Build the viewer payload and render a single HTML file."""

from __future__ import annotations

import hashlib
import json
import re
from html import escape
from pathlib import Path

from .citations import resolve_document, warning_lines
from .diff import known_paths, parse_unified_diff
from .walkthrough import parse_walkthrough


DIFF2HTML_VERSION = "3.4.56"
DIFF2HTML_CSS = (
    f"https://cdn.jsdelivr.net/npm/diff2html@{DIFF2HTML_VERSION}/bundles/css/diff2html.min.css"
)
DIFF2HTML_JS = (
    f"https://cdn.jsdelivr.net/npm/diff2html@{DIFF2HTML_VERSION}/bundles/js/diff2html-ui.min.js"
)

VIEWER = Path(__file__).resolve().parent / "viewer"


def _compress_ranges(numbers: set[int]) -> list[list[int]]:
    if not numbers:
        return []
    ordered = sorted(numbers)
    ranges: list[list[int]] = []
    start = prev = ordered[0]
    for number in ordered[1:]:
        if number == prev + 1:
            prev = number
            continue
        ranges.append([start, prev])
        start = prev = number
    ranges.append([start, prev])
    return ranges


def _public_file(file: dict, summaries: dict[str, str]) -> dict:
    path = file["old"] if file["deleted"] else file["new"]
    return {
        "old": file["old"],
        "new": file["new"],
        "lines": _compress_ranges(file["new_lines"]),
        "binary": file["binary"],
        "deleted": file["deleted"],
        "summary": summaries.get(path),
    }


def _storage_key(range_spec: str, sections: list[dict]) -> str:
    identity = range_spec + "\n" + "\n".join(f"{section['id']}\n{section['title']}" for section in sections)
    digest = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]
    return f"diff-walkthrough:{digest}"


def _review_fingerprint(section: dict, files: list[dict]) -> str:
    citations = []
    for ref in section["refs"]:
        target = [ref["raw"], ref["status"]]
        if ref["fileIndex"] is not None:
            file = files[ref["fileIndex"]]
            target.extend([file["old"], file["new"]])
            if ref["jump"] == "lines":
                for start, end, digest in file["hunks"]:
                    if start <= end and start <= ref["end"] and ref["start"] <= end:
                        target.append(digest.hexdigest())
            elif ref["jump"] == "file" or ref["status"] in ("binary", "deleted", "combined"):
                target.append(file["patch_hash"].hexdigest())
        citations.append(target)
    return hashlib.sha256(json.dumps(citations).encode("utf-8")).hexdigest()


def build_payload(diff_text: str, markdown: str, range_spec: str, output_format: str) -> dict:
    files = parse_unified_diff(diff_text)
    document = parse_walkthrough(markdown, known_paths(files))
    resolve_document(files, document)
    for section in document["sections"]:
        section["reviewFingerprint"] = _review_fingerprint(section, files)
    return {
        "title": document["title"],
        "range": range_spec,
        "outputFormat": output_format,
        "storageKey": _storage_key(range_spec, document["sections"]),
        "intro": document["intro"],
        "introRefs": document["introRefs"],
        "sections": document["sections"],
        "files": [_public_file(file, document["fileSummaries"]) for file in files],
        "diff": diff_text,
        "warnings": warning_lines(document),
    }


def encode_payload(payload: dict) -> str:
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return raw.replace("<", "\\u003c")


def render_html(payload: dict) -> str:
    template = (VIEWER / "page.html").read_text(encoding="utf-8")
    header = payload.get("header", {})
    title = escape(header.get("title") or "Diff walkthrough")
    meta = ""
    if header.get("title") or header.get("markdown"):
        first_paragraph = re.split(r"\n\s*\n", header["markdown"], maxsplit=1)[0]
        description = escape(" ".join(first_paragraph.split()))
        meta = (
            f'<meta name="description" content="{description}">\n'
            f'<meta property="og:title" content="{title}">\n'
            f'<meta property="og:description" content="{description}">\n'
            '<meta property="og:type" content="website">\n'
            '<meta name="twitter:card" content="summary">\n'
            f'<meta name="twitter:title" content="{title}">\n'
            f'<meta name="twitter:description" content="{description}">'
        )
    return (
        template.replace("@@CSS@@", DIFF2HTML_CSS)
        .replace("@@JS@@", DIFF2HTML_JS)
        .replace("@@VIEWER_CSS@@", (VIEWER / "viewer.css").read_text(encoding="utf-8"))
        .replace("@@VIEWER_JS@@", (VIEWER / "viewer.js").read_text(encoding="utf-8"))
        .replace("@@PAYLOAD@@", encode_payload(payload))
        .replace("@@PAGE_HEAD@@", f"<title>{title}</title>\n{meta}", 1)
    )
