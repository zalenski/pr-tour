#!/usr/bin/env node
// Rebuild the README screenshot from this example.
// Commits are resolved by subject so a rebase still finds them.
// before/ and the toy files are the same diff after a squash.

import { spawnSync } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const BASE_SUBJECT = "Add greeting toy files";
const CHANGE_SUBJECT = "Personalize the greeting";
const EXAMPLE_DIR = "examples/tiny-diff";
const TOY_FILES = ["banner.py", "greet.py", "who.py"];
const RANGE = "before..after";

function repoRoot() {
  const start = path.dirname(fileURLToPath(import.meta.url));
  const result = spawnSync("git", ["-C", start, "rev-parse", "--show-toplevel"], { encoding: "utf8" });
  if (result.status !== 0) {
    throw new Error((result.stderr || "not a git repository").trim());
  }
  return result.stdout.trim();
}

function git(repo, args) {
  const result = spawnSync("git", ["-C", repo, ...args], { encoding: "utf8" });
  if (result.status !== 0) {
    throw new Error((result.stderr || result.stdout || "git failed").trim());
  }
  return result;
}

function findCommit(repo, subject) {
  const result = git(repo, ["log", "-1", "--format=%H", "--grep", `^${subject}$`, "HEAD"]);
  return result.stdout.trim();
}

function blob(repo, rev, rel) {
  const result = spawnSync("git", ["-C", repo, "show", `${rev}:${rel}`]);
  if (result.status !== 0) {
    throw new Error((result.stderr || `missing ${rev}:${rel}`).toString().trim());
  }
  return result.stdout;
}

function verifyCommits(repo, base, change) {
  const names = git(repo, ["diff", "--name-only", `${base}..${change}`]).stdout.split("\n").filter((line) => {
    return line.trim().length > 0;
  });
  const expected = TOY_FILES.map((name) => {
    return `${EXAMPLE_DIR}/${name}`;
  });
  const sameList = names.length === expected.length && expected.every((rel) => {
    return names.includes(rel);
  });
  if (!sameList) {
    throw new Error(`Demo commits should touch only ${expected.join(", ")}`);
  }
  for (const name of TOY_FILES) {
    const rel = `${EXAMPLE_DIR}/${name}`;
    const before = fs.readFileSync(path.join(repo, EXAMPLE_DIR, "before", name));
    const after = fs.readFileSync(path.join(repo, rel));
    if (!blob(repo, base, rel).equals(before)) {
      throw new Error(`before/${name} does not match "${BASE_SUBJECT}"`);
    }
    if (!blob(repo, change, rel).equals(after)) {
      throw new Error(`${rel} does not match "${CHANGE_SUBJECT}"`);
    }
  }
}

function writeToy(repo, sourceDir) {
  for (const name of TOY_FILES) {
    const dest = path.join(repo, EXAMPLE_DIR, name);
    fs.mkdirSync(path.dirname(dest), { recursive: true });
    fs.copyFileSync(path.join(sourceDir, name), dest);
  }
}

function commitTree(repo, message) {
  git(repo, ["add", "--", EXAMPLE_DIR]);
  git(repo, [
    "-c", "user.name=pr-tour",
    "-c", "user.email=pr-tour@example.com",
    "-c", "commit.gpgsign=false",
    "commit", "-m", message,
  ]);
}

function buildSnapshot(root) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "pr-tour-shot-"));
  git(dir, ["init", "-b", "before"]);
  writeToy(dir, path.join(root, EXAMPLE_DIR, "before"));
  commitTree(dir, BASE_SUBJECT);
  git(dir, ["checkout", "-b", "after"]);
  writeToy(dir, path.join(root, EXAMPLE_DIR));
  commitTree(dir, CHANGE_SUBJECT);
  return dir;
}

function renderTour(root, repo, outFile) {
  const result = spawnSync(path.join(root, "pr-tour"), [
    "render",
    "--no-open",
    "--repo", repo,
    "--range", RANGE,
    "--walkthrough", path.join(root, EXAMPLE_DIR, "walkthrough.md"),
    "--out", outFile,
  ], { encoding: "utf8" });
  if (result.status !== 0) {
    throw new Error((result.stderr || result.stdout || "pr-tour failed").trim());
  }
  const warnings = (result.stderr || "").split("\n").filter((line) => {
    return line.startsWith("warning:");
  });
  if (warnings.length > 0) {
    throw new Error(warnings.join("\n"));
  }
  process.stdout.write(result.stdout);
}

function serve(file) {
  const body = fs.readFileSync(file);
  return new Promise((resolve, reject) => {
    const server = http.createServer((req, res) => {
      res.setHeader("content-type", "text/html; charset=utf-8");
      res.end(body);
    });
    server.listen(0, "127.0.0.1", () => {
      const address = server.address();
      if (!address || typeof address === "string") {
        reject(new Error("could not bind a local port"));
        return;
      }
      resolve({ server, url: `http://127.0.0.1:${address.port}/` });
    });
  });
}

async function loadPlaywright() {
  try {
    return await import("playwright");
  } catch (err) {
    console.error("Install Playwright, then rerun this script:");
    console.error("  npm install --no-save --prefix examples/tiny-diff playwright");
    console.error(err && err.message ? err.message : err);
    process.exit(1);
  }
}

async function launchBrowser(chromium) {
  const options = {
    headless: true,
    args: ["--no-sandbox", "--disable-dev-shm-usage", "--hide-scrollbars"],
  };
  try {
    return await chromium.launch({ ...options, channel: "chrome" });
  } catch (err) {
    const detail = err && err.message ? err.message : err;
    console.error(`Chrome channel failed (${detail}); trying Playwright Chromium.`);
    return await chromium.launch(options);
  }
}

async function shoot(htmlFile, pngFile) {
  const playwright = await loadPlaywright();
  const hosted = await serve(htmlFile);
  const browser = await launchBrowser(playwright.chromium);
  try {
    const page = await browser.newPage({
      viewport: { width: 1280, height: 900 },
      deviceScaleFactor: 2,
    });
    await page.goto(hosted.url, { waitUntil: "networkidle" });
    await page.waitForSelector(".d2h-file-wrapper");
    await page.locator(".walk-back").nth(2).waitFor();
    await page.evaluate(() => {
      document.querySelector(".panes").style.setProperty("--walk-width", "460px");
    });
    await page.evaluate(() => document.fonts.ready);
    const layout = await page.evaluate(() => {
      const badges = Array.from(document.querySelectorAll(".walk-back")).map((node) => {
        const rect = node.getBoundingClientRect();
        return { text: node.textContent.trim(), top: rect.top };
      });
      badges.sort((left, right) => {
        return left.top - right.top;
      });
      const indexes = Array.from(document.querySelectorAll(".walk-index")).map((node) => {
        return node.textContent.trim();
      });
      const panes = [document.querySelector("#walk"), document.querySelector("#diff")];
      let bottom = document.querySelector(".topbar").getBoundingClientRect().bottom;
      for (const pane of panes) {
        for (const child of pane.children) {
          const rect = child.getBoundingClientRect();
          if (rect.bottom > bottom) {
            bottom = rect.bottom;
          }
        }
      }
      return {
        badges: badges.map((badge) => {
          return badge.text;
        }),
        indexes,
        height: Math.ceil(bottom + 24),
      };
    });
    if (layout.indexes.join(",") !== "1,2,3") {
      throw new Error(`Walkthrough numbers were ${layout.indexes.join(", ")}`);
    }
    if (layout.badges.join(",") !== "3,1,2") {
      throw new Error(`Diff markers were ${layout.badges.join(", ")}`);
    }
    await page.setViewportSize({ width: 1280, height: layout.height });
    await page.screenshot({ path: pngFile, type: "png" });
  } finally {
    await browser.close();
    await new Promise((resolve) => {
      hosted.server.close(resolve);
    });
  }
}

async function main() {
  const root = repoRoot();
  const base = findCommit(root, BASE_SUBJECT);
  const change = findCommit(root, CHANGE_SUBJECT);
  if (base && change) {
    verifyCommits(root, base, change);
    console.log(`Using demo commits ${base.slice(0, 9)}..${change.slice(0, 9)}`);
  } else if (base || change) {
    throw new Error("Found only one demo commit. Expected both subjects, or neither after a squash.");
  } else {
    console.log("Demo commits not found; diffing before/ against the toy files.");
  }
  const snapshot = buildSnapshot(root);
  const pngFile = path.resolve(root, process.argv[2] || path.join(EXAMPLE_DIR, "screenshot.png"));
  try {
    renderTour(root, snapshot, path.join(snapshot, "tour.html"));
    await shoot(path.join(snapshot, "tour.html"), pngFile);
  } finally {
    fs.rmSync(snapshot, { recursive: true, force: true });
  }
  console.log(`Wrote ${pngFile}`);
}

main().catch((err) => {
  console.error(err && err.message ? err.message : err);
  process.exit(1);
});
