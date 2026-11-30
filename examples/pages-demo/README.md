# GitHub Pages demo

Walkthrough sources for a public demo of [pr-tour](https://github.com/zalenski/pr-tour). The published site is served at https://zalenski.github.io/pr-tour/. [`.github/workflows/pages.yml`](../../.github/workflows/pages.yml) regenerates it on every push to `main`.

The demo walks through four commits in this repository.

1. `5578628ca` shows stacked diffs in one viewer.
2. `ddb27c518` moves the copy icon next to the filename.
3. `32e7d8b89` lets the file icon toggle diffs independently of Viewed.
4. `55bb6d681` keeps line numbers aligned while scrolling.

Generate both layouts into an output directory.

```bash
./examples/pages-demo/generate.sh site
```

The script passes [welcome.md](welcome.md) to `pr-tour render --header` for both layouts. It writes `index.html` and `side-by-side.html`, with links to both layouts and the repository in the header.
