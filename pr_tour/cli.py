"""Generate and optionally open a pull request tour from the command line."""

from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
import webbrowser
from collections import Counter
from pathlib import Path

from .render import build_payload, render_html
from .walkthrough import parse_header


def die(message: str, code: int = 1) -> None:
    print(f"error: {message}", file=sys.stderr)
    raise SystemExit(code)


def git_diff(repo: Path, range_spec: str) -> str:
    if not repo.exists():
        die(f"repository not found: {repo}")
    probe = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--is-inside-work-tree"],
        capture_output=True,
        text=True,
    )
    if probe.returncode != 0 or probe.stdout.strip() != "true":
        detail = probe.stderr.strip() or f"not a git repository: {repo}"
        die(detail)
    proc = subprocess.run(
        ["git", "-C", str(repo), "diff", "--no-color", "--no-ext-diff", "--no-relative", "-U3", range_spec],
        capture_output=True,
        text=True,
        errors="replace",
    )
    if proc.returncode != 0:
        detail = proc.stderr.strip() or "git diff failed"
        die(detail)
    return proc.stdout


def describe_revision(repo: Path, revision: str) -> str:
    git = ["git", "-C", str(repo)]
    symbolic = subprocess.run(
        git + ["rev-parse", "--symbolic-full-name", "--verify", "--end-of-options", revision],
        capture_output=True, text=True, errors="replace",
    )
    name = symbolic.stdout.strip() if symbolic.returncode == 0 else ""
    if not name:
        exact = subprocess.run(
            git + ["describe", "--all", "--exact-match", "--", revision],
            capture_output=True, text=True, errors="replace",
        )
        name = exact.stdout.strip() if exact.returncode == 0 else ""
    if not name and revision == "HEAD":
        detached = subprocess.run(
            git + ["rev-parse", "--short", "HEAD"], capture_output=True, text=True,
        )
        name = detached.stdout.strip() if detached.returncode == 0 else ""
    return re.sub(r"^(?:refs/)?(?:heads|remotes|tags)/", "", name) or revision


def diff_label(repo: Path, range_spec: str) -> str:
    parts = re.split(r"(\.{2,3})", range_spec, maxsplit=1)
    if len(parts) == 1:
        return describe_revision(repo, range_spec)
    left, separator, right = parts
    return f"{describe_revision(repo, left or 'HEAD')} {separator} {describe_revision(repo, right or 'HEAD')}"


def open_browser(path: Path) -> None:
    path = path.resolve()
    uri = path.as_uri()
    try:
        if sys.platform == "darwin":
            subprocess.run(["/usr/bin/open", str(path)], check=True)
            return
        opened = webbrowser.open(uri)
    except (OSError, subprocess.CalledProcessError, webbrowser.Error) as exc:
        print(f"Could not open a browser ({exc}). Open this file instead:\n{uri}", file=sys.stderr)
        return
    if not opened:
        print(f"Could not open a browser. Open this file instead:\n{uri}", file=sys.stderr)


class DiffOption(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        options = getattr(namespace, self.dest, None)
        if options is None:
            options = []
            setattr(namespace, self.dest, options)
        options.append((option_string, values))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pr-tour",
        description="Read a Git diff with an annotated walkthrough.",
    )
    commands = parser.add_subparsers(dest="command", required=True, title="commands")
    render = commands.add_parser(
        "render",
        help="Generate and optionally open a walkthrough.",
        description=(
            "Write a GitHub-style diff beside a markdown walkthrough and open it "
            "in the default browser. References use new-side line numbers, for "
            "example path/File.java:120-140. Repeat the --range and --walkthrough "
            "pair to include multiple diffs on one page."
        ),
    )
    commands.add_parser(
        "prompt",
        help="Print walkthrough instructions for a coding agent.",
        description="Print the Markdown instructions for writing a walkthrough.",
    )
    render.add_argument(
        "--range",
        required=True,
        action=DiffOption,
        dest="diff_options",
        metavar="RANGE",
        help="Revision range passed to git diff, such as main...HEAD or COMMIT^..COMMIT. Repeat for multiple diffs.",
    )
    render.add_argument(
        "--walkthrough",
        required=True,
        action="append",
        help=(
            "Markdown file whose ## sections cite files and line ranges. "
            "For multiple diffs, provide one --walkthrough per --range."
        ),
    )
    render.add_argument(
        "--header",
        type=Path,
        help="Markdown file for a welcome header above the walkthrough and diff.",
    )
    render.add_argument(
        "--repo",
        action=DiffOption,
        dest="diff_options",
        metavar="PATH",
        help=(
            "Git working tree for the following ranges (default: current directory). "
            "Place before the first --range and repeat to switch repositories."
        ),
    )
    render.add_argument(
        "--side-by-side",
        action="store_true",
        help="Render the diff in two columns. The default is a single unified column.",
    )
    render.add_argument(
        "--no-open",
        action="store_true",
        help="Write the HTML file without opening a browser.",
    )
    render.add_argument(
        "--out",
        default="diff-walkthrough.html",
        help="Output HTML path (default: diff-walkthrough.html in the current directory).",
    )
    return parser


def read_markdown(path: Path, kind: str) -> str:
    if not path.is_file():
        die(f"{kind} not found: {path}")
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        die(f"could not read {path}: {exc}")


def repo_ranges(parser: argparse.ArgumentParser, options: list[tuple[str, str]]) -> list[tuple[Path, str]]:
    if options[0][0] != "--repo" and any(flag == "--repo" for flag, _ in options):
        parser.error("place the first --repo before the first --range (use --repo . for the current directory)")

    repo = Path.cwd()
    ranges = []
    pending_repo = False
    for flag, value in options:
        if flag == "--repo":
            if pending_repo:
                parser.error("provide at least one --range after each --repo")
            repo = Path(value).expanduser().resolve()
            pending_repo = True
        else:
            ranges.append((repo, value))
            pending_repo = False
    if pending_repo:
        parser.error("provide at least one --range after each --repo")
    return ranges


def build_tour(
    repo: Path, range_spec: str, walkthrough_path: Path, output_format: str, *, identify_repo: bool = False
) -> dict:
    markdown = read_markdown(walkthrough_path, "walkthrough")
    payload = build_payload(git_diff(repo, range_spec), markdown, range_spec, output_format)
    payload["rangeLabel"] = diff_label(repo, range_spec)
    if identify_repo:
        payload["rangeLabel"] = f"{repo.name} · {payload['rangeLabel']}"
        repo_key = hashlib.sha256(bytes(repo)).hexdigest()[:16]
        payload["storageKey"] += f":{repo_key}"
    return payload


def distinguish_review_keys(tours: list[dict], walkthroughs: list[Path]) -> None:
    counts = Counter(tour["storageKey"] for tour in tours)
    occurrences: Counter[str] = Counter()
    for tour, walkthrough in zip(tours, walkthroughs):
        key = tour["storageKey"]
        if counts[key] > 1:
            # Keep the identity of different notes stable when the stack is reordered.
            path_hash = hashlib.sha256(str(walkthrough.resolve()).encode("utf-8")).hexdigest()[:16]
            distinct_key = f"{key}:{path_hash}"
            occurrences[distinct_key] += 1
            tour["storageKey"] = f"{distinct_key}:{occurrences[distinct_key]}"


def main(argv: list[str] | None = None) -> None:
    if argv is None:
        argv = sys.argv[1:]
    parser = build_parser()
    args = parser.parse_args(argv or ["--help"])

    if args.command == "prompt":
        prompt_path = Path(__file__).resolve().parent.parent / "WALKTHROUGH_PROMPT.md"
        try:
            prompt = prompt_path.read_text(encoding="utf-8")
        except OSError as exc:
            die(f"could not read {prompt_path}: {exc}")
        print(prompt, end="")
        return

    ranges = repo_ranges(parser, args.diff_options)
    if len(ranges) != len(args.walkthrough):
        parser.error("provide one --walkthrough for each --range")
    header = parse_header(read_markdown(args.header, "header")) if args.header is not None else None
    output_format = "side-by-side" if args.side_by_side else "line-by-line"
    walkthroughs = [Path(path) for path in args.walkthrough]
    identify_repo = len({repo for repo, _ in ranges}) > 1
    tours = [
        build_tour(repo, range_spec, walkthrough, output_format, identify_repo=identify_repo)
        for (repo, range_spec), walkthrough in zip(ranges, walkthroughs)
    ]
    distinguish_review_keys(tours, walkthroughs)
    payload = tours[0] if len(tours) == 1 else {"tours": tours}
    if header is not None:
        payload["header"] = header
    out = Path(args.out).expanduser()
    try:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_html(payload), encoding="utf-8")
    except OSError as exc:
        die(f"could not write {out}: {exc}")
    print(f"Wrote {out.resolve()}")
    for tour in tours:
        ref_count = len(tour["introRefs"]) + sum(len(section["refs"]) for section in tour["sections"])
        label = f"{tour['rangeLabel']}: " if len(tours) > 1 else ""
        print(
            f"{label}{len(tour['sections'])} section(s), {ref_count} reference(s), "
            f"{len(tour['warnings'])} warning(s)."
        )
        for warning in tour["warnings"]:
            print(f"warning: {label}{warning}", file=sys.stderr)
    if not args.no_open:
        open_browser(out)
