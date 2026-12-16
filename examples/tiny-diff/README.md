# Tiny diff for the README screenshot

This example is the picture at the top of the README. Three small files form a greeting. The walkthrough visits them in story order, and the diff lists them alphabetically, so the markers beside the diff read 3, 1, 2 from top to bottom.

## Demo commits

The diff is two commits in this repository:

1. `Add greeting toy files` adds `banner.py`, `greet.py`, and `who.py`.
2. `Personalize the greeting` changes those three files.

The walkthrough range is those commits: the first through the second.

## Why the screenshot does not use raw hashes

`screenshot.mjs` finds the commits with `git log --grep` on those exact subjects. A rebase rewrites hashes and leaves the subjects in place, so the same lookup still finds them. The script then checks that `before/` matches the first commit and that the toy files match the second.

A squash merge keeps the file contents and drops both commits, so the subjects are gone. The script still has the two trees: `before/` is the first commit, and the toy files are the second. It builds a temporary repository from those copies, on branches named `before` and `after`, and renders `before..after`.

That range is the same diff either way, and the label in the picture stays `before .. after` after a rebase or a squash. When the commits are still in history, the script checks them and exits if the copies have drifted.

```bash
npm install --no-save --prefix examples/tiny-diff playwright
node examples/tiny-diff/screenshot.mjs
```

The script screenshots a headless Chrome (or Playwright's Chromium) and writes `screenshot.png`.
