#!/usr/bin/env python3
"""Add demo chrome (title, intro, repo link) to a rendered pr-tour HTML page."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_URL = "https://github.com/zalenski/pr-tour"
PAGES_URL = "https://zalenski.github.io/pr-tour/"
TITLE = "pr-tour — touring its own recent work"
DESCRIPTION = (
    "A live demo of pr-tour: a guided walkthrough of pull request diffs. "
    "Notes on the left, the diff on the right."
)

BANNER_CSS = """
  .product a { color: inherit; text-decoration: none; }
  .product a:hover, .product a:focus-visible { color: var(--blue); }
  .demo-banner {
    flex: 0 0 auto;
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 16px;
    padding: 8px 16px;
    background: var(--canvas);
    border-bottom: 1px solid var(--line);
    color: var(--muted);
    font-size: 13px;
    line-height: 1.45;
  }
  .demo-banner a { color: var(--blue); font-weight: 600; text-decoration: none; }
  .demo-banner a:hover, .demo-banner a:focus-visible { text-decoration: underline; }
  .demo-banner-links { display: flex; gap: 14px; flex: 0 0 auto; }
  @media (max-width: 720px) {
    .demo-banner { flex-direction: column; align-items: flex-start; gap: 6px; }
  }
""".strip("\n")

BANNER_HTML = """
  <div class="demo-banner">
    <p class="demo-banner-copy">
      Live demo of <a href="{repo}">pr-tour</a> — a guided walkthrough of pull request diffs.
      Click a citation to jump, a numbered marker to come back.
      This stack is pr-tour touring its own recent work.
    </p>
    <p class="demo-banner-links">
      <a href="{repo}">GitHub</a>
      <a href="{other_href}">{other_label}</a>
    </p>
  </div>
""".strip("\n")

HEAD_EXTRAS = """
<meta name="description" content="{description}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:type" content="website">
<meta property="og:url" content="{pages}">
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{description}">
""".strip("\n")

TITLE_SCRIPT = f"""
<script>
document.title = {TITLE!r};
</script>
""".strip("\n")


def polish(html: str, *, side_by_side: bool) -> str:
    if "<div class=\"app\">" not in html:
        raise SystemExit("error: unexpected HTML, missing .app container")
    if "demo-banner" in html:
        return html

    other_href = "index.html" if side_by_side else "side-by-side.html"
    other_label = "Unified view" if side_by_side else "Side-by-side view"
    banner = BANNER_HTML.format(repo=REPO_URL, other_href=other_href, other_label=other_label)
    head = HEAD_EXTRAS.format(description=DESCRIPTION, title=TITLE, pages=PAGES_URL)

    html = html.replace(
        "<title>Diff walkthrough</title>",
        f"<title>{TITLE}</title>\n{head}",
        1,
    )
    html = html.replace(
        "<span class=\"product\">Diff walkthrough</span>",
        f"<span class=\"product\"><a href=\"{REPO_URL}\">pr-tour</a></span>",
        1,
    )
    # Inject CSS before the closing </style> in the template head.
    style_close = html.find("</style>")
    if style_close == -1:
        raise SystemExit("error: unexpected HTML, missing </style>")
    html = html[:style_close] + BANNER_CSS + "\n" + html[style_close:]
    html = html.replace(
        "<div class=\"app\">\n  <header class=\"topbar\">",
        "<div class=\"app\">\n" + banner + "\n  <header class=\"topbar\">",
        1,
    )
    if not html.rstrip().endswith("</html>"):
        raise SystemExit("error: unexpected HTML, missing </html>")
    html = html.rstrip()[:-len("</html>")].rstrip() + "\n" + TITLE_SCRIPT + "\n</html>\n"
    return html


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("html", type=Path, help="Rendered walkthrough HTML to polish in place.")
    parser.add_argument(
        "--side-by-side",
        action="store_true",
        help="Treat this file as the side-by-side variant (links back to index.html).",
    )
    args = parser.parse_args()
    text = args.html.read_text(encoding="utf-8")
    args.html.write_text(polish(text, side_by_side=args.side_by_side), encoding="utf-8")
    print(f"Polished {args.html.resolve()}")


if __name__ == "__main__":
    main()
