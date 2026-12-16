# pr-tour

[![Walkthrough on the left, diff on the right. The markers read 3, 1, 2.](examples/tiny-diff/screenshot.png)](https://zalenski.github.io/pr-tour/)

Review a change with the explanation right beside the diff. Jump straight to the lines each section explains and check it off when you’re done.

No Python packages to install. Clone this repo, give your coding agent the path to `pr-tour`, and ask it for a guided tour of a Git diff.

[Try the live demo](https://zalenski.github.io/pr-tour/). The walkthrough sources are in [examples/pages-demo](examples/pages-demo/).

## Use with a coding agent

Start the agent in the project you want to review and ask it for a tour.

> Run `pr-tour prompt` and follow its instructions. Read the diff for `main...HEAD`, save the walkthrough as `notes.md`, and open it with `pr-tour render --range main...HEAD --walkthrough notes.md`.

Use the path to your checkout's `pr-tour` executable if it isn't on the agent's `PATH`. For a file-only or headless run, add `--no-open` and ask for the generated HTML path.

For a *Winnie-the-Pooh*-inspired tour, ask for a light storybook touch in the chapter headings, like “In which a newline causes rather a lot of trouble.” The rest can be warm and conversational while staying focused on the change.

## Usage

The CLI runs on Python 3 and Git. The browser loads [diff2html](https://github.com/rtfpessoa/diff2html) from jsDelivr.

```bash
./pr-tour render \
  --range main...HEAD \
  --walkthrough notes.md
```

The command writes `diff-walkthrough.html` in the current directory and opens it. Other flags:

| Flag | Meaning |
| --- | --- |
| `--header FILE` | Markdown welcome header for the whole page. |
| `--repo PATH` | Working tree for the following ranges. Place before the first `--range`. Default: the current directory. |
| `--side-by-side` | Two-column diff. The default is a single unified column. |
| `--no-open` | Write the HTML file and do not open a browser. |
| `--out FILE` | Output path. Default: `diff-walkthrough.html`. |

The range is passed to `git diff -U3` (three lines of context, so the result does not depend on your `diff.context` setting). Use `base...head`, `base..head`, or `COMMIT^..COMMIT` for a single commit. `git diff COMMIT` compares the working tree to that commit, which is usually not what you want.

Citations that are not in the diff are printed as `warning:` lines and shown in yellow on the page. The HTML file is still written.

Use `--header welcome.md` to give the whole page a welcome or reading guide. A leading `#` heading sets the page title. Use links starting with `./` to connect local HTML files, as in the [demo header](examples/pages-demo/welcome.md).

## Stacked PRs

Repeat `--range` and `--walkthrough` in the order you want to review them.

```bash
./pr-tour render \
  --range main...parser --walkthrough parser.md \
  --range parser...caller --walkthrough caller.md
```

One page shows the walkthroughs on the left and the diffs on the right. Use the menu to show all diffs or focus on one. Each walkthrough links to its own diff.

Repeat `--repo` to switch repositories within a tour. Each path applies until the next `--repo`. Use `--repo .` if the tour starts in the current repository.

```bash
pr-tour render \
  --repo ../api --range main...HEAD --walkthrough api.md \
  --repo ../web --range main...HEAD --walkthrough web.md
```

## Review progress

When you regenerate a walkthrough with the same range and section headings, a section stays checked if its citations still point to the same hunk content. A change to an added, removed, or context line anywhere in a cited hunk reopens that section. A whole-file citation tracks the file's entire patch. The first time you regenerate with this version, sections checked by older viewers start unchecked.

Uncheck a section to review it again, or click **Clear review marks** beside the reviewed count to reset the walkthroughs currently shown.

## Walkthrough format

Write the walkthrough in Markdown. Readers can review it section by section and click citations to jump straight to the relevant change.

```markdown
## Parser change

The new parser keeps continuation lines.

`src/Parser.java:120-140`

An indented line is appended to the current entry.
```

Cite a file path to jump to the whole file, or include new-side line numbers to highlight specific lines in the diff. The [walkthrough prompt](WALKTHROUGH_PROMPT.md) has the full format.

Add a `## File summaries` block to show one short sentence below each file header in the diff pane.

```markdown
## File summaries

- `src/Parser.java` Keeps continuation lines.
```

Use the new path for a rename and the old path for a deletion.

## Example

The [Mac Dock icons walkthrough](examples/mac-dock-icons.md) covers commit `91b56d74` (`fix: mac dock icons`). Point `--repo` at a checkout that contains that commit.

```bash
./pr-tour render \
  --repo /path/to/checkout \
  --range 91b56d743e9ef9462bdae37fc6fc31dce9f2e232^..91b56d743e9ef9462bdae37fc6fc31dce9f2e232 \
  --walkthrough examples/mac-dock-icons.md
```

Add `--side-by-side` to show each file in two columns.

Add `#balloon-utility` to the page URL, or open it with `?section=balloon-utility`, to land on that section. Section ids are the heading text in lowercase with spaces turned into hyphens.

## Tests

Run the colocated tests from the repository root.

```bash
python3 -m unittest discover -p '*_test.py'
```

## License

[MIT](LICENSE)
