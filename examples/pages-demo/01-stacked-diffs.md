# One page, a whole stack

“One page, a whole stack” shows how pr-tour brings several diffs together so you can review related changes in the order you choose. The demo follows it with three smaller viewer fixes, with a touch of *Winnie-the-Pooh* in the chapter headings.

## File summaries

- `README.md` Documents repeating `--range` and `--walkthrough` for stacked PRs.
- `WALKTHROUGH_PROMPT.md` Tells agents to write one walkthrough per diff and cite only that diff.
- `pr_tour/cli.py` Accepts repeated range/walkthrough pairs and emits one page of tours.
- `pr_tour/cli_test.py` Checks that a stack keeps each diff, citation, and storage key separate.
- `pr_tour/viewer/page.html` Adds a hidden tour picker to the top bar.
- `pr_tour/viewer/viewer.css` Styles the picker and separates stacked walkthroughs and diffs.
- `pr_tour/viewer/viewer.js` Renders each tour on its own, then lets the menu show one or all of them.

## In which the diffs are put in order

Repeat `--range` and `--walkthrough` once per diff, in reading order. The CLI pairs them up and puts all the tours into one HTML file.

`pr_tour/cli.py:110-124`

`pr_tour/cli.py:189-199`

## In which each diff is given an address of its own

Two diffs can change the same line of the same file. Each tour's links still lead to its own diff, and its review marks are kept separately.

`pr_tour/viewer/viewer.js:1085-1115`

`pr_tour/viewer/viewer.js:499-518`

`pr_tour/cli.py:161-171`

The viewer prefixes file anchors with the tour ID. If two tours would share a review key, the CLI uses the walkthrough path to tell them apart.

## In which one diff gets the whole stage

The menu above can show just one step or bring the whole stack back. It shows or hides the matching blocks on both sides together.

`pr_tour/viewer/viewer.js:1132-1152`

The other steps stay in place, so switching back to **All diffs** brings them back in the same order.
