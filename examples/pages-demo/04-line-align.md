# Keep line numbers with their rows

When you scrolled down a diff, the code moved while the line numbers stayed put. The numbers now follow their rows vertically and stay at the left edge when you scroll sideways.

## File summaries

- `pr_tour/viewer/viewer.css` Makes unified and side-by-side line-number cells sticky on the left, with a reserved gutter width.

## In which the line numbers finally come along

`isolation: isolate` on the file diff creates a stacking context so `z-index: 1` on the line-number cells keeps them above scrolling code but below the sticky file headers. `display: table-cell` puts the numbers back in the row layout if other CSS had taken them out of it.

`pr_tour/viewer/viewer.css:91-98`

## In which Owl makes room for two sets of numbers

Unified diffs get a wider gutter (`7.5em`) because both old and new numbers sit in one cell. Side-by-side numbers use `4em`. A little padding on the code cells keeps the text clear of the sticky gutter.

`pr_tour/viewer/viewer.css:99-101`
