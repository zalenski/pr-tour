"""Resolve walkthrough citations against parsed diff hunks."""

from __future__ import annotations


def _format_lines(numbers: list[int]) -> str:
    if not numbers:
        return ""
    groups: list[str] = []
    start = prev = numbers[0]
    for number in numbers[1:]:
        if number == prev + 1:
            prev = number
            continue
        groups.append(str(start) if start == prev else f"{start}-{prev}")
        start = prev = number
    groups.append(str(start) if start == prev else f"{start}-{prev}")
    if len(groups) > 6:
        hidden = len(groups) - 6
        return ", ".join(groups[:6]) + f", and {hidden} more"
    return ", ".join(groups)


def _matching_indexes(files: list[dict], path: str) -> tuple[list[int], list[int]]:
    new_hits = [index for index, file in enumerate(files) if file["new"] == path]
    old_hits = [
        index
        for index, file in enumerate(files)
        if file["old"] == path and file["new"] != path
    ]
    return new_hits, old_hits


def resolve_ref(ref: dict, files: list[dict]) -> None:
    if ref["start"] is None:
        _resolve_file_ref(ref, files)
        return
    if ref["end"] < ref["start"] or ref["start"] < 1:
        ref["status"] = "bad-range"
        ref["jump"] = "none"
        ref["message"] = f'{ref["raw"]} is not a valid new-side line range.'
        return
    new_hits, old_hits = _matching_indexes(files, ref["path"])
    renamed = False
    ambiguous = False
    if new_hits:
        index = new_hits[0]
        ambiguous = len(new_hits) > 1
    elif old_hits:
        index = old_hits[0]
        ambiguous = len(old_hits) > 1
        file = files[index]
        if file["deleted"] or file["new"] == "/dev/null":
            ref["fileIndex"] = index
            ref["status"] = "deleted"
            ref["jump"] = "none"
            ref["message"] = (
                f'{ref["path"]} was deleted in this diff, so it has no new-side lines.'
            )
            return
        renamed = True
    else:
        ref["status"] = "missing-file"
        ref["jump"] = "none"
        ref["message"] = f'No file "{ref["path"]}" in this diff.'
        return
    file = files[index]
    ref["fileIndex"] = index
    if file["binary"]:
        ref["status"] = "binary"
        ref["jump"] = "none"
        ref["message"] = f'{ref["path"]} is a binary file in this diff, so it has no line numbers.'
        return
    if file["combined"]:
        ref["status"] = "combined"
        ref["jump"] = "none"
        ref["message"] = (
            f'{ref["path"]} comes from a combined merge diff. '
            "Line links are resolved only for ordinary unified diffs."
        )
        return
    present = [number for number in range(ref["start"], ref["end"] + 1) if number in file["new_lines"]]
    missing = [number for number in range(ref["start"], ref["end"] + 1) if number not in file["new_lines"]]
    notes: list[str] = []
    if renamed:
        notes.append(
            f'{ref["path"]} was renamed to {file["new"]}. '
            f'This link follows the new file; cite {file["new"]} next time.'
        )
    if ambiguous:
        notes.append(f'{ref["path"]} appears more than once in this diff. The link uses the first copy.')
    if not present:
        ref["jump"] = "none"
        ref["status"] = "outside"
        if not file["new_lines"]:
            detail = (
                f'{ref["path"]} is in this diff without line text '
                f'(for example a pure rename or a mode change), so {ref["raw"]} cannot be highlighted.'
            )
        else:
            detail = (
                f'{ref["raw"]} is outside this diff. '
                "Reference added lines, or context lines within 3 lines of a change."
            )
        if notes:
            detail = detail + " " + " ".join(notes)
        ref["message"] = detail
        return
    if missing:
        ref["status"] = "partial"
        ref["jump"] = "lines"
        notes.append(
            f'Some lines in {ref["raw"]} are outside this diff ({_format_lines(missing)}). '
            "The lines that are present are still highlighted."
        )
        ref["message"] = " ".join(notes)
        return
    if notes:
        ref["status"] = "renamed" if renamed else "ambiguous"
        ref["jump"] = "lines"
        ref["message"] = " ".join(notes)
        return
    ref["status"] = "ok"
    ref["jump"] = "lines"
    ref["message"] = None


def _resolve_file_ref(ref: dict, files: list[dict]) -> None:
    new_hits, old_hits = _matching_indexes(files, ref["path"])
    if new_hits:
        index = new_hits[0]
        ambiguous = len(new_hits) > 1
    elif old_hits:
        index = old_hits[0]
        ambiguous = len(old_hits) > 1
    else:
        direct = [index for index, file in enumerate(files) if file["old"] == ref["path"]]
        if not direct:
            ref["status"] = "missing-file"
            ref["jump"] = "none"
            ref["message"] = f'No file "{ref["path"]}" in this diff.'
            return
        index = direct[0]
        ambiguous = len(direct) > 1
    ref["fileIndex"] = index
    ref["status"] = "ambiguous" if ambiguous else "file"
    ref["jump"] = "file"
    ref["message"] = (
        f'{ref["path"]} appears more than once in this diff. The link uses the first copy.'
        if ambiguous
        else None
    )


def resolve_document(files: list[dict], document: dict) -> None:
    for ref in document["introRefs"]:
        resolve_ref(ref, files)
    for section in document["sections"]:
        for ref in section["refs"]:
            resolve_ref(ref, files)


def warning_lines(document: dict) -> list[str]:
    lines: list[str] = []
    label = document["title"] or "Introduction"
    for ref in document["introRefs"]:
        if ref.get("message"):
            lines.append(f"{label}: {ref['message']}")
    for section in document["sections"]:
        for ref in section["refs"]:
            if ref.get("message"):
                lines.append(f"{section['title']}: {ref['message']}")
    return lines
