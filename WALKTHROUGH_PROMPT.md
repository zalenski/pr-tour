# Annotate this diff for the walkthrough viewer

Write a markdown walkthrough of the diff the user gave you, then give the exact command that opens it in the viewer.

The viewer shows your markdown on the left and the full `git diff -U3` on the right. Clicking a citation scrolls the diff to that file and line range. You choose the citations. The viewer resolves them. It does not use generated HTML ids.

## What to output

Two parts, in this order:

1. The walkthrough markdown, and nothing else in that part. If you can write files, save this part as the walkthrough file. Do not put the launch command inside that file.
2. One shell command that launches the viewer with the range the user named.

If the user did not name a range, do not invent one. Say which range the command still needs. For a single commit the range is `COMMIT^..COMMIT`. A branch range looks like `main...HEAD`.

Typical command from the project being reviewed, with `pr-tour` on your `PATH`:

```bash
pr-tour render --range RANGE --walkthrough WALKTHROUGH.md
```

Put `--repo PATH` before the first `--range` when reviewing another repository. For a tour across repositories, repeat `--repo PATH` before switching. Each path applies to the ranges that follow it. Start with `--repo .` if the first diff is in the current repository. The diff is a single unified column. Do not pass `--side-by-side` unless the user asked for a two-column diff.

Rendering opens the viewer by default. Use that behavior when the user asks to see the tour and the session has desktop access. If the user wants only the HTML file or the session has no desktop access, add `--no-open` and give the user the generated HTML path.

For stacked PRs, write one walkthrough per diff. Use one render command with a repeated `--range RANGE --walkthrough FILE` pair for each diff, in the order the user wants to review them. Cite only the diff that belongs to each walkthrough.

If the user wants a welcome above both panels, pass its Markdown file with `--header FILE`. A leading `#` heading sets the page title.

## Document shape

```markdown
# Short title

Open with one or two sentences explaining what the PR changes and why it matters. Then add brief context if it helps readers follow the whole walkthrough, such as how the pieces fit together or a constraint that applies across sections. Explain details specific to a change in its section.

## File summaries

- `path/to/File.java` Keeps continuation lines.
- `path/to/Other.java` Passes the new parser options.

## Section title

Summarize this part of the change in one or two sentences.

`path/to/File.java:120-140`

Explain the relevant details after the citation.

## Next section

Summarize the next part of the change.

`path/to/Other.java:40-52`
```

- The first `#` heading is the title. It is not a reviewed section.
- Under `## File summaries`, state the main change in each file in one short plain-text sentence. Leave implementation details for the walkthrough. Start each bullet with the exact repository path in backticks. Use the new path for a rename and the old path for a deletion. Summaries appear only below file headers in the diff pane.
- The other `##` headings become walkthrough sections with a reviewed checkbox. Do not write `- [ ]`.
- Use `###` if you need a subheading inside a section. Do not use a second `#`.
- Keep each section to one idea. Open with a one- or two-sentence summary, then give the diff citations and explain the details. Put each citation in its own inline code span.
- Markdown such as lists, `inline code`, fenced code, and links is fine.
- Do not put a citation inside a fenced code block. Fenced code is not linked.
- Do not wrap the citation in extra words inside the backticks. The span is the whole reference.

## How to write a citation

A citation is an inline code span in one of these forms:

- `` `path/to/File.java:120-140` `` — inclusive new-side line range
- `` `path/to/File.java:120` `` — one new-side line
- `` `path/to/File.java` `` — the whole file, only when that exact path appears in the diff

Rules:

- `path` is the repository path from the diff, with forward slashes, and without the `a/` or `b/` prefix. For a rename, cite the new path.
- Line numbers are 1-based line numbers in the file **after** the change. They are the new-side numbers, not the old-side numbers and not a count of lines in the hunk.
- The end line is inclusive.
- There is no space around the colon. `File.java:120-140` is valid. `File.java: 120-140` is not a citation.
- Paths may contain spaces. The whole span is still the citation: `` `dir/my file.txt:10-12` ``.
- Do not cite a diff2html id, a hunk header, or a `@@` line.

Count new-side numbers from the hunk header. `@@ -10,3 +10,4 @@` means the next new-side line is 10. Then:

- a line that starts with `+` is new-side line N, then N increases by 1
- a line that starts with a space is new-side line N, then N increases by 1
- a line that starts with `-` is old-side only, and N stays the same
- `\ No newline at end of file` does not change N

```
@@ -10,3 +10,4 @@ class A {
 same          <- new line 10
-old
+new1          <- new line 11
+new2          <- new line 12
 same2         <- new line 13
```

The citation for the two added lines is `` `src/A.java:11-12` ``.

The viewer runs `git diff -U3`, so the diff contains three lines of unchanged context around each change. Cite added lines freely. Cite an unchanged line only when it sits within those three lines. A line that exists in the new file but is not in a hunk cannot be highlighted, and the viewer will show a warning instead of guessing.

Deleted files have no new-side lines. Describe the deletion in prose, or cite the bare path so the view jumps to the file, and do not cite `path:line`. Binary files have no line numbers. For a rename, cite the new path.

## Tone

Introduce details in the order the reader needs them. Explain what the code does and why in short paragraphs. Use identifiers from the diff where they clarify the explanation, and skip changes that do not help the reader follow the PR.

Use plain, descriptive headings by default. If the reader wants a *Winnie-the-Pooh*-inspired tour, give the `##` walkthrough headings a light storybook cadence. “In which…” (or “Där…” in Swedish) is one option. Let the change supply the joke.

Keep the title and prose natural and focused on the change. A little warmth is welcome. Save the storybook flourishes for the chapter headings. Keep file summaries short and direct.
