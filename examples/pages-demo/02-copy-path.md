# Move path copying next to the filename

The copy-path control leaves the right edge of the file header and sits beside the filename as a compact icon button. The path is still copied to the clipboard, but status lives in a tooltip, and a failed clipboard write selects a fallback field instead of opening `window.prompt`.

## File summaries

- `pr_tour/viewer/viewer.js` Builds an icon button next to the filename, with tooltip status and a textarea fallback.
- `pr_tour/viewer/viewer.css` Styles the icon, hover, copied checkmark, tooltip, and fallback field.

## In which the copy button moves a little closer

`addCopyPath` now looks up `.d2h-file-name` and refuses to run if that element is missing. The button is inserted with `name.after`, so it stays next to the path instead of being appended to the whole header (`margin-left: auto` is also gone from the CSS).

`pr_tour/viewer/viewer.js:649-665`

`pr_tour/viewer/viewer.js:706`

## In which a small click gets an answer

The button no longer rewrites its own text. `setStatus` stores a `data-copy-state`, updates the accessible label, and writes the same label into a tooltip that appears on hover, focus, or a successful copy. A click first shows “Copying…”, then “Copied ✂︎” for three seconds before returning to the idle label.

`pr_tour/viewer/viewer.js:667-673`

`pr_tour/viewer/viewer.js:677-679`

`pr_tour/viewer/viewer.js:701-704`

## In which the path stays put when the clipboard says no

If `navigator.clipboard.writeText` throws, the viewer inserts a read-only textarea after the file header, focuses and selects the path, and sets the status to “Path selected”. A later successful copy removes that field.

`pr_tour/viewer/viewer.js:683-694`

`pr_tour/viewer/viewer.js:697-700`

## In which two little squares become a tick

The CSS draws the two overlapping rectangles of a copy icon with `::before` and `::after`, then swaps the front face for a rotated border checkmark in the `copied` state. `--copy-surface` keeps that front face painted with the button background, including on hover. A dark tooltip sits under the button, and `.copy-path-fallback` is a monospace field under the header.

`pr_tour/viewer/viewer.css:224-268`

`pr_tour/viewer/viewer.css:269-297`
