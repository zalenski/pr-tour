# Fold file diffs independently of Viewed

The file icon now opens and closes the diff independently of Viewed. You can revisit a file and keep its Viewed mark, even when you jump to it from a citation.

## File summaries

- `pr_tour/viewer/viewer.js` Wraps the file icon in a toggle button and keeps Viewed as a separate checkbox.
- `pr_tour/viewer/viewer.css` Shares the compact header-button style with the copy-path control and adds spacing for the new toggle.

## In which the file shutters get a new keeper

diff2html still draws the file list and its visibility toggle, but `fileContentToggle` is turned off so the library does not attach its own collapse behavior to the file body. `bindFileControls` takes over that job after the diff is rendered.

`pr_tour/viewer/viewer.js:483`

`pr_tour/viewer/viewer.js:1176-1178`

## In which one rule opens and closes the file

`expandWrapper` is replaced by `setFileExpanded(wrapper, expanded)`. It toggles `d2h-d-none` on the file body and, when the new icon button is present, keeps `aria-expanded`, `title`, and `aria-label` in sync.

`pr_tour/viewer/viewer.js:779-793`

## In which a file is folded away and still remembered

The Viewed checkbox still uses diff2html’s `.d2h-file-collapse` label, which this code unhides and listens to. Checking it collapses the file; unchecking expands it. That is now just one caller of `setFileExpanded`. The file-type SVG is wrapped in a `.file-toggle` button that flips the same expanded state from the current `d2h-d-none` class, without touching the checkbox.

`pr_tour/viewer/viewer.js:795-824`

## In which a citation knocks and the file opens

Highlighting a citation calls `setFileExpanded(ref.wrapper, true)`, so a jump from the walkthrough opens the file without clearing a Viewed mark.

`pr_tour/viewer/viewer.js:832`

## In which two buttons find their places

`.file-toggle` reuses the 28px icon-button rules introduced for `.copy-path`, then adds its own end margin and a focus ring. The copy button keeps its start margin so the two controls sit on opposite sides of the filename.

`pr_tour/viewer/viewer.css:224`

`pr_tour/viewer/viewer.css:239-242`

`pr_tour/viewer/viewer.css:317`
