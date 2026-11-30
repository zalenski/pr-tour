"use strict";

var pageData = JSON.parse(document.getElementById("walk-data").textContent);
var walkPane = document.getElementById("walk");
var diffPane = document.getElementById("diff");
var tours = [];
var sections = [];
var sectionById = new Map();
var SECTION_ACCENTS = ["blue", "teal", "violet", "rust", "rose", "olive", "ochre"];

function escapeHtml(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function scrollBehavior(instant) {
  if (instant || document.documentElement.getAttribute("data-instant") === "1") {
    return "auto";
  }
  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    return "auto";
  }
  return "smooth";
}

function scrollPaneTo(pane, el, instant) {
  var paneRect = pane.getBoundingClientRect();
  var elRect = el.getBoundingClientRect();
  var next = pane.scrollTop + (elRect.top - paneRect.top) - 56;
  if (next < 0) {
    next = 0;
  }
  pane.scrollTo({top: next, behavior: scrollBehavior(instant)});
}

function flash(el) {
  if (!el) {
    return;
  }
  el.classList.remove("walk-flash");
  void el.offsetWidth;
  el.classList.add("walk-flash");
}

function loadState(storageKey) {
  try {
    var raw = localStorage.getItem(storageKey);
    if (!raw) {
      return {};
    }
    var parsed = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") {
      return {};
    }
    return parsed;
  } catch (err) {
    return {};
  }
}

function saveState(storageKey, state) {
  try {
    if (Object.keys(state).length) {
      localStorage.setItem(storageKey, JSON.stringify(state));
    } else {
      localStorage.removeItem(storageKey);
    }
  } catch (err) {
    return;
  }
}

function showReviewState(article, checked) {
  for (var box of article.querySelectorAll(".walk-reviewed")) {
    box.checked = checked;
  }
  article.classList.toggle("is-reviewed", checked);
}

function clearReviewed() {
  for (var tour of tours) {
    if (tour.walk.hidden) {
      continue;
    }
    saveState(tour.data.storageKey, {});
    for (var article of tour.walk.querySelectorAll(".walk-section.is-reviewed")) {
      showReviewState(article, false);
    }
  }
  updateReviewed();
}

function updateReviewed() {
  var selector = ".walk-step:not([hidden]) .walk-section";
  var total = walkPane.querySelectorAll(selector).length;
  var done = walkPane.querySelectorAll(selector + ".is-reviewed").length;
  var el = document.getElementById("reviewed-count");
  var clear = document.getElementById("clear-reviewed");
  clear.hidden = !total;
  clear.disabled = !done && !tours.some(function (tour) {
    return !tour.walk.hidden && Object.keys(loadState(tour.data.storageKey)).length;
  });
  if (!total) {
    el.hidden = true;
    return;
  }
  el.hidden = false;
  el.textContent = "Reviewed " + done + "/" + total;
}

function updateAttention() {
  var unresolved = 0;
  var s;
  var r;
  for (s = 0; s < sections.length; s += 1) {
    if (sections[s].el.closest(".walk-step").hidden) {
      continue;
    }
    for (r = 0; r < sections[s].refs.length; r += 1) {
      var ref = sections[s].refs[r];
      var quiet = (ref.status === "ok" || ref.status === "file") && ref.jump !== "none";
      if (!quiet) {
        unresolved += 1;
      }
    }
  }
  var el = document.getElementById("attention");
  if (!unresolved) {
    el.hidden = true;
    el.textContent = "";
    return;
  }
  el.hidden = false;
  el.textContent = unresolved === 1 ? "1 reference needs attention" : unresolved + " references need attention";
}

function isFence(line) {
  return /^ {0,3}```/.test(line);
}

function isBlockStart(line) {
  if (isFence(line)) {
    return true;
  }
  if (/^ {0,3}#{1,6}\s/.test(line)) {
    return true;
  }
  if (/^ {0,3}>\s?/.test(line)) {
    return true;
  }
  if (/^ {0,3}[-*]\s/.test(line)) {
    return true;
  }
  if (/^ {0,3}\d+\.\s/.test(line)) {
    return true;
  }
  if (/^ {0,3}([-*_])\1{2,}\s*$/.test(line)) {
    return true;
  }
  return false;
}

function safeUrl(url) {
  var trimmed = String(url || "").trim();
  if (/^(https?:\/\/|mailto:|\.\.?\/)/i.test(trimmed)) {
    return trimmed;
  }
  return "";
}

function renderCode(content, refs, cursor, sectionId) {
  var text = content.trim();
  var ref = refs[cursor.n];
  if (ref && ref.raw === text) {
    var index = cursor.n;
    cursor.n += 1;
    var label = escapeHtml(ref.raw).split("/").join("/<wbr>");
    return '<button type="button" class="ref-link" data-section-id="' + escapeHtml(sectionId) + '" data-ref-index="' + index + '">' + label + "</button>";
  }
  return "<code>" + escapeHtml(content) + "</code>";
}

function renderInline(raw, refs, cursor, sectionId) {
  var html = "";
  var i = 0;
  while (i < raw.length) {
    if (raw.charAt(i) === "`") {
      var endCode = raw.indexOf("`", i + 1);
      if (endCode === -1) {
        html += escapeHtml(raw.slice(i));
        break;
      }
      html += renderCode(raw.slice(i + 1, endCode), refs, cursor, sectionId);
      i = endCode + 1;
      continue;
    }
    if (raw.startsWith("**", i)) {
      var endBold = raw.indexOf("**", i + 2);
      if (endBold !== -1) {
        html += "<strong>" + renderInline(raw.slice(i + 2, endBold), refs, cursor, sectionId) + "</strong>";
        i = endBold + 2;
        continue;
      }
    }
    if (raw.charAt(i) === "*" && raw.charAt(i + 1) !== "*") {
      var endEm = raw.indexOf("*", i + 1);
      if (endEm > i + 1) {
        html += "<em>" + renderInline(raw.slice(i + 1, endEm), refs, cursor, sectionId) + "</em>";
        i = endEm + 1;
        continue;
      }
    }
    if (raw.charAt(i) === "[") {
      var labelEnd = raw.indexOf("](", i + 1);
      if (labelEnd !== -1) {
        var urlEnd = raw.indexOf(")", labelEnd + 2);
        if (urlEnd !== -1) {
          var label = raw.slice(i + 1, labelEnd);
          var href = safeUrl(raw.slice(labelEnd + 2, urlEnd));
          var inner = renderInline(label, refs, cursor, sectionId);
          if (href) {
            html += '<a href="' + escapeHtml(href) + '" rel="noreferrer">' + inner + "</a>";
          } else {
            html += inner;
          }
          i = urlEnd + 1;
          continue;
        }
      }
    }
    var next = raw.length;
    var specials = ["`", "*", "["];
    var s;
    for (s = 0; s < specials.length; s += 1) {
      var at = raw.indexOf(specials[s], i);
      if (raw.charAt(i) === specials[s]) {
        at = i;
      }
      if (at !== -1 && at >= i && at < next) {
        if (at === i) {
          next = i + 1;
        } else {
          next = at;
        }
      }
    }
    html += escapeHtml(raw.slice(i, next));
    i = next;
  }
  return html;
}

function renderMarkdown(src, refs, cursor, sectionId) {
  var lines = String(src || "").replace(/\r\n/g, "\n").split("\n");
  var html = [];
  var i = 0;
  while (i < lines.length) {
    var line = lines[i];
    if (isFence(line)) {
      var buf = [];
      i += 1;
      while (i < lines.length && !isFence(lines[i])) {
        buf.push(lines[i]);
        i += 1;
      }
      if (i < lines.length) {
        i += 1;
      }
      html.push("<pre><code>" + escapeHtml(buf.join("\n")) + "</code></pre>");
      continue;
    }
    if (line.trim() === "") {
      i += 1;
      continue;
    }
    var heading = /^ {0,3}(#{1,6})\s+(.*)$/.exec(line);
    if (heading) {
      var level = heading[1].length;
      if (level < 3) {
        level = 3;
      }
      html.push("<h" + level + ">" + renderInline(heading[2], refs, cursor, sectionId) + "</h" + level + ">");
      i += 1;
      continue;
    }
    if (/^ {0,3}([-*_])\1{2,}\s*$/.test(line)) {
      html.push("<hr>");
      i += 1;
      continue;
    }
    if (/^ {0,3}>\s?/.test(line)) {
      var quoted = [];
      while (i < lines.length && /^ {0,3}>\s?/.test(lines[i])) {
        quoted.push(lines[i].replace(/^ {0,3}>\s?/, ""));
        i += 1;
      }
      html.push("<blockquote>" + renderMarkdown(quoted.join("\n"), refs, cursor, sectionId) + "</blockquote>");
      continue;
    }
    if (/^ {0,3}[-*]\s+/.test(line)) {
      var items = [];
      while (i < lines.length && /^ {0,3}[-*]\s+/.test(lines[i])) {
        var item = lines[i].replace(/^ {0,3}[-*]\s+/, "");
        items.push("<li>" + renderInline(item, refs, cursor, sectionId) + "</li>");
        i += 1;
      }
      html.push("<ul>" + items.join("") + "</ul>");
      continue;
    }
    if (/^ {0,3}\d+\.\s+/.test(line)) {
      var ordered = [];
      while (i < lines.length && /^ {0,3}\d+\.\s+/.test(lines[i])) {
        var text = lines[i].replace(/^ {0,3}\d+\.\s+/, "");
        ordered.push("<li>" + renderInline(text, refs, cursor, sectionId) + "</li>");
        i += 1;
      }
      html.push("<ol>" + ordered.join("") + "</ol>");
      continue;
    }
    var para = [];
    while (i < lines.length && lines[i].trim() !== "" && !isBlockStart(lines[i])) {
      para.push(lines[i].trim());
      i += 1;
    }
    html.push("<p>" + renderInline(para.join(" "), refs, cursor, sectionId) + "</p>");
  }
  return html.join("\n");
}

function bindReview(section, article, storageKey) {
  var state = loadState(storageKey);
  showReviewState(article, state[section.id] === section.reviewFingerprint);
  article.addEventListener("change", function (event) {
    if (!event.target.matches(".walk-reviewed")) {
      return;
    }
    var checked = event.target.checked;
    var current = loadState(storageKey);
    if (checked) {
      current[section.id] = section.reviewFingerprint;
    } else {
      delete current[section.id];
    }
    saveState(storageKey, current);
    showReviewState(article, checked);
    updateReviewed();
  });
}

function showWarnings(section) {
  var host = section.warningsHost;
  if (!host) {
    return;
  }
  host.textContent = "";
  var i;
  for (i = 0; i < section.warningTexts.length; i += 1) {
    var paragraph = document.createElement("p");
    paragraph.className = "walk-warning";
    paragraph.textContent = section.warningTexts[i];
    host.appendChild(paragraph);
  }
}

function renderWalk(tour) {
  var data = tour.data;
  var title = document.createElement("h1");
  title.className = "walk-title";
  title.id = tour.prefix + "walk-intro";
  title.textContent = data.title || "Diff walkthrough";
  tour.walk.appendChild(title);
  var introHost = document.createElement("div");
  introHost.className = "walk-intro";
  var introWarnings = document.createElement("div");
  introWarnings.className = "walk-warnings";
  var introId = tour.prefix + "@intro";
  if ((data.intro || "").trim() || (data.introRefs || []).length) {
    var introCursor = {n: 0};
    introHost.innerHTML = renderMarkdown(data.intro || "", data.introRefs || [], introCursor, introId);
    tour.walk.appendChild(introHost);
    tour.walk.appendChild(introWarnings);
  }
  var introSection = {
    id: introId,
    title: data.title || "Introduction",
    refs: data.introRefs || [],
    el: introHost,
    anchor: title,
    headingButton: null,
    warningsHost: introWarnings,
    warningTexts: [],
    number: "",
    accent: "blue",
    primary: null,
    review: false
  };
  if (introSection.refs.length) {
    tour.sections.push(introSection);
  }
  var index;
  for (index = 0; index < data.sections.length; index += 1) {
    var source = data.sections[index];
    var id = tour.prefix + source.id;
    var accent = SECTION_ACCENTS[index % SECTION_ACCENTS.length];
    var article = document.createElement("article");
    article.className = "walk-section";
    article.id = "section-" + id;
    article.dataset.sectionAccent = accent;
    var head = document.createElement("div");
    head.className = "walk-section-head";
    var input = document.createElement("input");
    input.type = "checkbox";
    input.className = "walk-reviewed";
    input.setAttribute("aria-label", "Mark reviewed: " + source.title);
    var heading = document.createElement("h2");
    var button = document.createElement("button");
    button.type = "button";
    button.className = "walk-jump";
    button.setAttribute("data-primary", "1");
    button.setAttribute("data-section-id", id);
    var number = document.createElement("span");
    number.className = "walk-index";
    number.textContent = String(index + 1);
    var label = document.createElement("span");
    label.className = "walk-label";
    label.textContent = source.title;
    button.appendChild(number);
    button.appendChild(label);
    heading.appendChild(button);
    head.appendChild(input);
    head.appendChild(heading);
    var warnings = document.createElement("div");
    warnings.className = "walk-warnings";
    var body = document.createElement("div");
    body.className = "walk-body";
    var cursor = {n: 0};
    body.innerHTML = renderMarkdown(source.markdown || "", source.refs || [], cursor, id);
    var footer = document.createElement("label");
    footer.className = "walk-review-end";
    footer.append(input.cloneNode(), "Reviewed");
    article.appendChild(head);
    article.appendChild(warnings);
    article.appendChild(body);
    article.appendChild(footer);
    tour.walk.appendChild(article);
    var section = {
      id: id,
      title: source.title,
      refs: source.refs || [],
      el: article,
      anchor: article,
      headingButton: button,
      warningsHost: warnings,
      warningTexts: [],
      number: String(index + 1),
      accent: accent,
      primary: null,
      review: true,
      renderedRefs: cursor.n
    };
    tour.sections.push(section);
    bindReview(source, article, data.storageKey);
  }
}

function diffConstructor() {
  if (typeof Diff2HtmlUI === "function") {
    return Diff2HtmlUI;
  }
  if (typeof Diff2HtmlUI === "object" && Diff2HtmlUI && typeof Diff2HtmlUI.Diff2HtmlUI === "function") {
    return Diff2HtmlUI.Diff2HtmlUI;
  }
  return null;
}

function drawDiff(tour, host) {
  if (!String(tour.data.diff || "").trim()) {
    host.innerHTML = '<p class="walk-empty">This range has no diff.</p>';
    return false;
  }
  var Ctor = diffConstructor();
  if (!Ctor) {
    host.innerHTML = '<p class="walk-load-error">Could not load diff2html from the CDN. Check the network connection and reload.</p>';
    return false;
  }
  try {
    var ui = new Ctor(host, tour.data.diff, {
      drawFileList: true,
      fileListToggle: true,
      fileListStartVisible: true,
      fileContentToggle: false,
      matching: "lines",
      outputFormat: tour.data.outputFormat || "line-by-line",
      highlight: true,
      colorScheme: "light",
      stickyFileHeaders: true,
      synchronisedScroll: true
    });
    ui.draw();
    return true;
  } catch (err) {
    host.innerHTML = '<p class="walk-load-error">The diff viewer failed: ' + escapeHtml(err && err.message ? err.message : err) + "</p>";
    return false;
  }
}

function prefixDiffIds(host, prefix) {
  var ids = new Map();
  for (var element of host.querySelectorAll("[id]")) {
    var id = element.id;
    element.id = prefix + id;
    ids.set(id, element.id);
  }
  for (var link of host.querySelectorAll('a[href^="#"]')) {
    var target = ids.get(link.getAttribute("href").slice(1));
    if (target) {
      link.setAttribute("href", "#" + target);
    }
  }
  for (var label of host.querySelectorAll("label[for]")) {
    var input = ids.get(label.htmlFor);
    if (input) {
      label.htmlFor = input;
    }
  }
}

function parseLineNumber(text) {
  var trimmed = String(text || "").replace(/\u200b/g, "").trim();
  if (!/^\d+$/.test(trimmed)) {
    return null;
  }
  return parseInt(trimmed, 10);
}

function indexWrapper(wrapper) {
  var map = new Map();
  var sides = wrapper.querySelectorAll(".d2h-file-side-diff");
  var sideBySide = sides.length >= 2;
  var root = sideBySide ? sides[1] : wrapper;
  var rows = root.querySelectorAll("tr");
  var i;
  for (i = 0; i < rows.length; i += 1) {
    var tr = rows[i];
    var number = null;
    if (sideBySide) {
      var cell = tr.querySelector("td.d2h-code-side-linenumber");
      number = cell ? parseLineNumber(cell.textContent) : null;
    } else {
      var node = tr.querySelector(".line-num2");
      number = node ? parseLineNumber(node.textContent) : null;
    }
    if (number === null || map.has(number)) {
      continue;
    }
    tr.setAttribute("data-line", String(number));
    map.set(number, tr);
  }
  return map;
}

function fileLabel(wrapper) {
  var el = wrapper.querySelector(".d2h-file-name");
  if (!el) {
    return "";
  }
  return el.textContent.replace(/\s+/g, " ").trim();
}

function baseName(path) {
  if (!path) {
    return "";
  }
  var parts = path.split("/");
  return parts[parts.length - 1];
}

function candidatePaths(file) {
  var paths = [];
  if (file.new && file.new !== "/dev/null") {
    paths.push(file.new);
  }
  if (file.old && file.old !== "/dev/null") {
    paths.push(file.old);
  }
  return paths;
}

function nameMatches(wrapper, file, basenameOk) {
  var label = fileLabel(wrapper);
  var paths = candidatePaths(file);
  var i;
  for (i = 0; i < paths.length; i += 1) {
    if (label === paths[i]) {
      return true;
    }
  }
  if (!basenameOk) {
    return false;
  }
  for (i = 0; i < paths.length; i += 1) {
    var base = baseName(paths[i]);
    if (!base) {
      continue;
    }
    if (label === base || label.indexOf("/" + base) !== -1 || label.indexOf(base) !== -1) {
      return true;
    }
  }
  return false;
}

function bindFiles(host, fileList) {
  var nodes = Array.from(host.querySelectorAll(".d2h-file-wrapper"));
  var bound = new Array(fileList.length);
  var used = {};
  var i;
  for (i = 0; i < fileList.length; i += 1) {
    if (i < nodes.length && nameMatches(nodes[i], fileList[i], false)) {
      bound[i] = nodes[i];
      used[i] = true;
    }
  }
  var n;
  for (n = 0; n < fileList.length; n += 1) {
    if (bound[n]) {
      continue;
    }
    var w;
    for (w = 0; w < nodes.length; w += 1) {
      if (used[w]) {
        continue;
      }
      if (nameMatches(nodes[w], fileList[n], true)) {
        bound[n] = nodes[w];
        used[w] = true;
        break;
      }
    }
  }
  return bound;
}

function addFileSummary(wrapper, summary) {
  if (!wrapper || !summary) {
    return;
  }
  var header = wrapper.querySelector(".d2h-file-header");
  if (header) {
    var paragraph = document.createElement("p");
    paragraph.className = "diff-file-summary";
    paragraph.textContent = summary;
    header.after(paragraph);
  }
}

function addCopyPath(wrapper, file) {
  var header = wrapper && wrapper.querySelector(".d2h-file-header");
  var name = header && header.querySelector(".d2h-file-name");
  var path = file.deleted ? file.old : file.new;
  if (!name || !path || path === "/dev/null") {
    return;
  }
  var button = document.createElement("button");
  button.type = "button";
  button.className = "copy-path";
  var icon = document.createElement("span");
  icon.className = "copy-path-icon";
  icon.setAttribute("aria-hidden", "true");
  var tooltip = document.createElement("span");
  tooltip.className = "copy-path-tooltip";
  tooltip.setAttribute("aria-hidden", "true");
  button.append(icon, tooltip);
  button.setAttribute("aria-live", "polite");
  var copyLabel = "Copy path";
  function setStatus(state, label) {
    button.dataset.copyState = state;
    button.setAttribute("aria-label", label);
    tooltip.textContent = label;
  }
  setStatus("idle", copyLabel);

  var field;
  var reset;
  button.addEventListener("click", async function () {
    clearTimeout(reset);
    setStatus("pending", "Copying…");
    try {
      await navigator.clipboard.writeText(path);
    } catch {
      if (!field) {
        field = document.createElement("textarea");
        field.className = "copy-path-fallback";
        field.rows = 1;
        field.readOnly = true;
        field.value = path;
        field.setAttribute("aria-label", "File path selected for manual copying");
        header.after(field);
      }
      field.focus({preventScroll: true});
      field.select();
      setStatus("manual", "Path selected");
      return;
    }
    if (field) {
      field.remove();
      field = null;
    }
    setStatus("copied", "Copied ✂︎");
    reset = setTimeout(function () {
      setStatus("idle", copyLabel);
    }, 3000);
  });
  name.after(button);
}

function annotate(section, wrappers, lineMaps) {
  var warnings = [];
  var buttons = section.el ? section.el.querySelectorAll(".ref-link") : [];
  if (buttons.length !== section.refs.length) {
    warnings.push("The walkthrough view could not line up every reference. Expected " + section.refs.length + " links and found " + buttons.length + ".");
  }
  var i;
  for (i = 0; i < section.refs.length; i += 1) {
    var ref = section.refs[i];
    ref.rows = [];
    ref.wrapper = null;
    if (ref.fileIndex !== null && ref.fileIndex !== undefined) {
      ref.wrapper = wrappers[ref.fileIndex] || null;
    }
    if (ref.jump === "lines") {
      if (!ref.wrapper || ref.start === null || ref.start === undefined) {
        ref.jump = "none";
        warnings.push(ref.message || (ref.raw + " could not be highlighted in the rendered diff."));
      } else {
        var map = lineMaps[ref.fileIndex];
        var line;
        for (line = ref.start; line <= ref.end; line += 1) {
          if (map && map.has(line)) {
            ref.rows.push({line: line, tr: map.get(line)});
          }
        }
        if (!ref.rows.length) {
          ref.jump = "none";
          var extra = ref.raw + " is in the diff data, but the rendered view has no matching line to highlight.";
          warnings.push(ref.message ? ref.message + " " + extra : extra);
        } else if (ref.message) {
          warnings.push(ref.message);
        }
      }
    } else if (ref.jump === "file") {
      if (!ref.wrapper) {
        ref.jump = "none";
        warnings.push(ref.message || ("No rendered file for " + ref.raw + "."));
      } else if (ref.message) {
        warnings.push(ref.message);
      }
    } else if (ref.message) {
      warnings.push(ref.message);
    }
    if (buttons[i] && ref.jump === "none") {
      buttons[i].classList.add("is-broken");
    }
  }
  section.primary = null;
  for (i = 0; i < section.refs.length; i += 1) {
    if (section.refs[i].jump === "lines" || section.refs[i].jump === "file") {
      section.primary = section.refs[i];
      break;
    }
  }
  if (!section.primary && section.headingButton) {
    section.headingButton.classList.add("is-static");
  }
  section.warningTexts = warnings;
  showWarnings(section);
}

function clearHighlights() {
  var nodes = document.querySelectorAll(".walk-hit, .walk-file-focus");
  var i;
  for (i = 0; i < nodes.length; i += 1) {
    nodes[i].classList.remove("walk-hit", "walk-hit-start", "walk-hit-end", "walk-file-focus");
  }
}

function setFileExpanded(wrapper, expanded) {
  if (!wrapper) {
    return;
  }
  var content = wrapper.querySelector(".d2h-file-diff, .d2h-files-diff");
  if (content) {
    content.classList.toggle("d2h-d-none", !expanded);
  }
  var button = wrapper.querySelector(".file-toggle");
  if (button) {
    button.setAttribute("aria-expanded", String(expanded));
    button.title = expanded ? "Collapse diff" : "Expand diff";
    button.setAttribute("aria-label", button.title);
  }
}

function bindFileControls(wrapper) {
  var label = wrapper.querySelector(".d2h-file-collapse");
  var input = wrapper.querySelector(".d2h-file-collapse-input");
  if (label && input) {
    label.style.display = "flex";
    input.addEventListener("change", function () {
      label.classList.toggle("d2h-selected", input.checked);
      setFileExpanded(wrapper, !input.checked);
    });
  }

  var icon = wrapper.querySelector(".d2h-file-header .d2h-file-name-wrapper svg");
  var content = wrapper.querySelector(".d2h-file-diff, .d2h-files-diff");
  if (!icon || !content) {
    return;
  }
  var button = document.createElement("button");
  button.type = "button";
  button.className = "file-toggle";
  if (wrapper.id) {
    content.id = content.id || wrapper.id + "-content";
    button.setAttribute("aria-controls", content.id);
  }
  icon.replaceWith(button);
  icon.setAttribute("aria-hidden", "true");
  button.appendChild(icon);
  button.addEventListener("click", function () {
    setFileExpanded(wrapper, content.classList.contains("d2h-d-none"));
  });
  setFileExpanded(wrapper, !content.classList.contains("d2h-d-none"));
}

function applyHighlight(ref, scrollDiff, instant) {
  clearHighlights();
  if (!ref || ref.jump === "none") {
    return;
  }
  setFileExpanded(ref.wrapper, true);
  if (ref.jump === "file") {
    ref.wrapper.classList.add("walk-file-focus");
    if (scrollDiff) {
      scrollPaneTo(diffPane, ref.wrapper, instant);
    }
    return;
  }
  var rows = ref.rows || [];
  var i;
  for (i = 0; i < rows.length; i += 1) {
    rows[i].tr.classList.add("walk-hit");
  }
  if (!rows.length) {
    return;
  }
  rows[0].tr.classList.add("walk-hit-start");
  rows[rows.length - 1].tr.classList.add("walk-hit-end");
  var side = rows[0].tr.closest(".d2h-file-side-diff");
  if (side) {
    side.scrollLeft = 0;
  }
  if (scrollDiff) {
    scrollPaneTo(diffPane, rows[0].tr, instant);
  }
}

function setActive(section) {
  var i;
  for (i = 0; i < sections.length; i += 1) {
    if (!sections[i].review) {
      continue;
    }
    sections[i].el.classList.toggle("is-active", sections[i] === section);
  }
}

function activate(section, ref, scrollDiff, scrollWalk, instant) {
  if (section && section.review) {
    setActive(section);
  }
  if (!ref || ref.jump === "none") {
    flash(section ? section.warningsHost : null);
    if (scrollWalk && section && section.el) {
      scrollPaneTo(walkPane, section.el, instant);
    }
    return;
  }
  applyHighlight(ref, scrollDiff, instant);
  if (scrollWalk && section && section.el) {
    scrollPaneTo(walkPane, section.anchor, instant);
  }
}

function makeBadge(section, ref) {
  var button = document.createElement("button");
  button.type = "button";
  button.className = "walk-back";
  button.dataset.sectionAccent = section.accent;
  button.textContent = section.number || "i";
  button.title = "Walkthrough: " + section.title;
  button.setAttribute("data-section-id", section.id);
  button.addEventListener("click", function (event) {
    event.preventDefault();
    event.stopPropagation();
    if (section.review) {
      setActive(section);
    }
    flash(section.el);
    scrollPaneTo(walkPane, section.anchor, false);
    applyHighlight(ref, false, false);
  });
  return button;
}

function markCoverage(rows, accent) {
  var uncovered = rows.map(function (row) {
    return row.tr;
  }).filter(function (row) {
    return !row.classList.contains("walk-covered");
  });
  for (var i = 0; i < uncovered.length; i += 1) {
    var row = uncovered[i];
    row.classList.add("walk-covered");
    row.dataset.sectionAccent = accent;
    row.classList.toggle("walk-covered-start", row.previousElementSibling !== uncovered[i - 1]);
    row.classList.toggle("walk-covered-end", row.nextElementSibling !== uncovered[i + 1]);
  }
}

function addDiffMarkers() {
  var s;
  for (s = 0; s < sections.length; s += 1) {
    var section = sections[s];
    var r;
    for (r = 0; r < section.refs.length; r += 1) {
      var ref = section.refs[r];
      var button = makeBadge(section, ref);
      if (ref.jump === "lines" && ref.rows && ref.rows.length) {
        if (section.review) {
          markCoverage(ref.rows, section.accent);
        }
        var line = ref.rows[0].tr.querySelector(".d2h-code-side-line, .d2h-code-line");
        if (!line) {
          continue;
        }
        var holder = line.querySelector(":scope > .walk-backs");
        if (!holder) {
          holder = document.createElement("span");
          holder.className = "walk-backs";
          line.insertBefore(holder, line.firstChild);
        }
        holder.appendChild(button);
      } else if (ref.jump === "file" && ref.wrapper) {
        var name = ref.wrapper.querySelector(".d2h-file-name");
        if (!name || !name.parentNode) {
          continue;
        }
        var fileHolder = name.parentNode.querySelector(":scope > .walk-backs");
        if (!fileHolder) {
          fileHolder = document.createElement("span");
          fileHolder.className = "walk-backs";
          name.parentNode.insertBefore(fileHolder, name);
        }
        fileHolder.appendChild(button);
      }
    }
  }
}

function onWalkClick(event) {
  var button = event.target.closest("button");
  if (!button || !walkPane.contains(button)) {
    return;
  }
  var section = sectionById.get(button.getAttribute("data-section-id"));
  if (!section) {
    return;
  }
  if (button.hasAttribute("data-primary")) {
    if (section.primary) {
      activate(section, section.primary, true, false, false);
    } else {
      flash(section.warningsHost);
    }
    return;
  }
  if (!button.hasAttribute("data-ref-index")) {
    return;
  }
  var ref = section.refs[Number(button.getAttribute("data-ref-index"))];
  activate(section, ref, true, false, false);
}

function initialSectionId() {
  var params = new URLSearchParams(window.location.search);
  var fromQuery = params.get("section");
  if (fromQuery && sectionById.has(fromQuery)) {
    return fromQuery;
  }
  var hash = decodeURIComponent((window.location.hash || "").replace(/^#/, ""));
  if (hash && sectionById.has(hash)) {
    return hash;
  }
  return "";
}

function nearTop(pane, el) {
  if (!el) {
    return false;
  }
  var paneRect = pane.getBoundingClientRect();
  var rect = el.getBoundingClientRect();
  var delta = rect.top - paneRect.top;
  return delta >= -1 && delta <= 160;
}

function runAutotest(tour) {
  document.documentElement.setAttribute("data-instant", "1");
  var report = {scroll: {}, files: [], sections: [], warnings: []};
  walkPane.scrollTop = 0;
  diffPane.scrollTop = 0;
  diffPane.scrollTop = 80;
  var diffMoved = diffPane.scrollTop > 40;
  var walkStill = walkPane.scrollTop === 0;
  walkPane.scrollTop = 50;
  var walkMoved = walkPane.scrollTop > 20;
  var diffStill = diffPane.scrollTop > 40;
  report.scroll = {diffMoved: diffMoved, walkMoved: walkMoved, walkStill: walkStill, diffStill: diffStill};
  walkPane.scrollTop = 0;
  diffPane.scrollTop = 0;
  var f;
  for (f = 0; f < (tour.data.files || []).length; f += 1) {
    report.files.push({
      path: tour.data.files[f].new,
      bound: Boolean(tour.wrappers[f]),
      lines: tour.lineMaps[f] ? tour.lineMaps[f].size : 0
    });
  }
  var s;
  for (s = 0; s < tour.sections.length; s += 1) {
    var section = tour.sections[s];
    var refs = [];
    var r;
    for (r = 0; r < section.refs.length; r += 1) {
      var ref = section.refs[r];
      activate(section, ref, true, false, true);
      var hitLines = [];
      var hits = document.querySelectorAll("tr.walk-hit");
      var h;
      for (h = 0; h < hits.length; h += 1) {
        hitLines.push(Number(hits[h].getAttribute("data-line")));
      }
      var target = null;
      if (ref.jump === "lines" && ref.rows && ref.rows.length) {
        target = ref.rows[0].tr;
      } else if (ref.jump === "file") {
        target = ref.wrapper;
      }
      refs.push({
        raw: ref.raw,
        status: ref.status,
        jump: ref.jump,
        hitLines: hitLines,
        visible: target ? nearTop(diffPane, target) : false
      });
    }
    var back = null;
    var badges = tour.diff.querySelectorAll(".walk-back");
    var b;
    for (b = 0; b < badges.length; b += 1) {
      if (badges[b].getAttribute("data-section-id") === section.id) {
        back = badges[b];
        break;
      }
    }
    var backVisible = false;
    if (back) {
      back.click();
      backVisible = nearTop(walkPane, section.anchor);
    }
    var texts = [];
    var warningNodes = section.warningsHost ? section.warningsHost.querySelectorAll(".walk-warning") : [];
    var w;
    for (w = 0; w < warningNodes.length; w += 1) {
      texts.push(warningNodes[w].textContent);
      report.warnings.push(warningNodes[w].textContent);
    }
    report.sections.push({
      id: section.review ? section.id : "intro",
      refs: refs,
      backlink: Boolean(back),
      backVisible: backVisible,
      warnings: texts
    });
  }
  var box = tour.walk.querySelector(".walk-reviewed");
  if (box) {
    box.checked = true;
    box.dispatchEvent(new Event("change"));
    var stored = {};
    try {
      stored = JSON.parse(localStorage.getItem(tour.data.storageKey) || "{}");
    } catch (err) {
      stored = {error: String(err)};
    }
    var kept = box.closest(".walk-section").classList.contains("is-reviewed");
    box.checked = false;
    box.dispatchEvent(new Event("change"));
    var cleared = {};
    try {
      cleared = JSON.parse(localStorage.getItem(tour.data.storageKey) || "{}");
    } catch (err2) {
      cleared = {error: String(err2)};
    }
    report.reviewed = {stored: stored, keptClass: kept, cleared: cleared};
  }
  var pre = document.createElement("pre");
  pre.id = "walk-autotest";
  pre.textContent = JSON.stringify(report);
  document.body.appendChild(pre);
}

function bindPaneDivider() {
  var divider = document.getElementById("pane-divider");
  var panes = divider.parentElement;
  var drag = null;

  function setWidth(width) {
    var percent = Math.max(20, Math.min(80, width * 100 / panes.clientWidth));
    panes.style.setProperty("--walk-width", percent + "%");
  }

  function updateValue() {
    var percent = Math.round(walkPane.getBoundingClientRect().width * 100 / panes.clientWidth);
    divider.setAttribute("aria-valuenow", String(percent));
  }

  divider.addEventListener("pointerdown", function (event) {
    if (event.button !== 0 || drag) {
      return;
    }
    divider.focus();
    divider.setPointerCapture(event.pointerId);
    divider.classList.add("is-dragging");
    drag = { id: event.pointerId, x: event.clientX, width: walkPane.getBoundingClientRect().width };
    event.preventDefault();
  });
  divider.addEventListener("pointermove", function (event) {
    if (drag && event.pointerId === drag.id) {
      setWidth(drag.width + event.clientX - drag.x);
    }
  });
  divider.addEventListener("lostpointercapture", function () {
    drag = null;
    divider.classList.remove("is-dragging");
  });
  divider.addEventListener("keydown", function (event) {
    var width = walkPane.getBoundingClientRect().width;
    switch (event.key) {
      case "ArrowLeft": setWidth(width - 24); break;
      case "ArrowRight": setWidth(width + 24); break;
      case "Home": setWidth(0); break;
      case "End": setWidth(panes.clientWidth); break;
      default: return;
    }
    event.preventDefault();
  });
  new ResizeObserver(updateValue).observe(walkPane);
  updateValue();
}

function renderTour(data, prefix) {
  var tour = {
    data: data,
    prefix: prefix,
    sections: [],
    walk: document.createElement("section"),
    diff: document.createElement("section")
  };
  tour.walk.className = "walk-step";
  tour.diff.className = "diff-step";
  walkPane.appendChild(tour.walk);
  diffPane.appendChild(tour.diff);
  if (prefix) {
    var label = data.rangeLabel || data.range;
    var walkLabel = document.createElement("p");
    walkLabel.className = "walk-step-range";
    walkLabel.textContent = label;
    tour.walk.appendChild(walkLabel);
    var diffLabel = document.createElement("h2");
    diffLabel.className = "diff-step-range";
    diffLabel.textContent = label;
    tour.diff.appendChild(diffLabel);
  }
  renderWalk(tour);

  var host = document.createElement("div");
  tour.diff.appendChild(host);
  var ready = drawDiff(tour, host);
  if (ready && prefix) {
    prefixDiffIds(host, prefix);
  }
  for (var wrapper of host.querySelectorAll(".d2h-file-wrapper")) {
    bindFileControls(wrapper);
  }
  var files = data.files || [];
  tour.wrappers = ready ? bindFiles(host, files) : new Array(files.length);
  tour.lineMaps = files.map(function (file, index) {
    var wrapper = tour.wrappers[index];
    addCopyPath(wrapper, file);
    addFileSummary(wrapper, file.summary);
    return wrapper ? indexWrapper(wrapper) : new Map();
  });
  for (var section of tour.sections) {
    annotate(section, tour.wrappers, tour.lineMaps);
    sections.push(section);
    sectionById.set(section.id, section);
  }
  return tour;
}

function setupTourPicker() {
  var picker = document.getElementById("tour-picker");
  for (var tour of tours) {
    var option = document.createElement("option");
    option.value = tour.prefix;
    option.textContent = (tour.data.rangeLabel || tour.data.range) + " — " + tour.data.title;
    picker.appendChild(option);
  }
  picker.hidden = false;
  picker.addEventListener("change", function () {
    for (var tour of tours) {
      var hidden = picker.value !== "" && picker.value !== tour.prefix;
      tour.walk.hidden = hidden;
      tour.diff.hidden = hidden;
    }
    walkPane.scrollTop = 0;
    diffPane.scrollTop = 0;
    updateReviewed();
    updateAttention();
  });
}

function bindPageHeaderVisibility(container) {
  var content = container.querySelector(".page-header-content");
  var app = container.parentElement;
  var toolbar = app.querySelector(".topbar");
  var toggle = document.getElementById("page-header-toggle");
  var manual = null;
  var baseHeight = 0;
  var addedHeight = 0;
  var availableHeight = 0;
  var headerScrollTop = 0;
  var visibleHeight = 0;
  var frame = 0;
  var resuming = false;

  function headerOffset() {
    return Math.max(0, Math.min(content.scrollTop, content.scrollHeight - content.clientHeight));
  }

  function update() {
    frame = 0;
    var fullHeight = baseHeight + addedHeight;
    var maxHeight = addedHeight > 0 ? fullHeight + "px" : "";
    if (content.style.maxHeight !== maxHeight) {
      content.style.maxHeight = maxHeight;
      headerScrollTop = headerOffset();
    }
    var scroll = Math.max(0, walkPane.scrollTop, diffPane.scrollTop);
    var height = Math.max(0, fullHeight - scroll);
    if (manual) {
      height = manual.show ? fullHeight : 0;
    } else if (container.contains(document.activeElement)) {
      height = fullHeight;
    }
    if (height !== visibleHeight) {
      if (resuming && scrollBehavior(false) === "smooth") {
        container.classList.add("is-resuming");
      }
      visibleHeight = height;
      container.style.height = height + "px";
      if (manual) {
        // Resizing the panes can clamp their offsets near the bottom.
        manual.walkTop = walkPane.scrollTop;
        manual.diffTop = diffPane.scrollTop;
      }
    }
    resuming = false;
    var expanded = height > 0;
    if (toggle.getAttribute("aria-expanded") !== String(expanded)) {
      container.inert = !expanded;
      toggle.setAttribute("aria-expanded", String(expanded));
      toggle.textContent = expanded ? "Hide header" : "Show header";
    }
  }

  function scheduleUpdate() {
    if (!frame) {
      frame = requestAnimationFrame(update);
    }
  }

  function measure() {
    var naturalHeight = content.getBoundingClientRect().height + content.scrollHeight - content.clientHeight;
    baseHeight = Math.min(naturalHeight, app.clientHeight / 2);
    availableHeight = Math.max(0, Math.min(naturalHeight, app.clientHeight - toolbar.offsetHeight) - baseHeight);
    addedHeight = Math.min(addedHeight, availableHeight);
    scheduleUpdate();
  }

  function resizeHeader(delta) {
    var height = Math.max(0, Math.min(availableHeight, addedHeight + delta));
    if (height !== addedHeight) {
      addedHeight = height;
      scheduleUpdate();
    }
  }

  function onHeaderScroll() {
    var top = headerOffset();
    resizeHeader(top - headerScrollTop);
    headerScrollTop = top;
  }

  function onPaneScroll(event) {
    var pane = event.currentTarget;
    var key = pane === walkPane ? "walkTop" : "diffTop";
    var top = pane.scrollTop;
    if (manual && top !== manual[key]) {
      if (manual.show || top < manual[key]) {
        manual = null;
        resuming = true;
      } else {
        manual[key] = top;
      }
    }
    scheduleUpdate();
  }

  var observer = new ResizeObserver(measure);
  observer.observe(content);
  observer.observe(app);
  content.addEventListener("scroll", onHeaderScroll, {passive: true});
  content.addEventListener("wheel", function (event) {
    if (!event.ctrlKey && addedHeight > 0 && content.scrollTop <= 0 && event.deltaY < -Math.abs(event.deltaX)) {
      var scale = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? content.clientHeight : 1;
      resizeHeader(event.deltaY * scale);
    }
  }, {passive: true});
  walkPane.addEventListener("scroll", onPaneScroll, {passive: true});
  diffPane.addEventListener("scroll", onPaneScroll, {passive: true});
  container.addEventListener("focusin", scheduleUpdate);
  container.addEventListener("focusout", scheduleUpdate);
  container.addEventListener("transitionend", function (event) {
    if (event.target === container && event.propertyName === "height") {
      container.classList.remove("is-resuming");
    }
  });
  toggle.addEventListener("click", function () {
    container.classList.remove("is-resuming");
    resuming = false;
    addedHeight = 0;
    manual = {show: visibleHeight === 0, walkTop: walkPane.scrollTop, diffTop: diffPane.scrollTop};
    scheduleUpdate();
  });
  measure();
  toggle.hidden = false;
}

function renderPageHeader(header) {
  if (!header || (!header.title && !header.markdown)) {
    return;
  }
  var heading = document.getElementById("page-heading");
  heading.textContent = header.title;
  heading.hidden = !header.title;
  if (header.title) {
    document.title = header.title;
  }
  document.getElementById("page-header-body").innerHTML = renderMarkdown(header.markdown, [], {n: 0}, "");
  var container = document.getElementById("page-header");
  container.hidden = false;
  bindPageHeaderVisibility(container);
}

function main() {
  bindPaneDivider();
  var entries = pageData.tours || [pageData];
  var multiple = entries.length > 1;
  walkPane.textContent = "";
  diffPane.textContent = "";
  tours = entries.map(function (data, index) {
    return renderTour(data, multiple ? "tour-" + (index + 1) + "-" : "");
  });
  var chip = document.getElementById("range-chip");
  if (multiple) {
    chip.hidden = true;
    document.title = "Diff walkthrough — " + tours.length + " diffs";
    setupTourPicker();
  } else {
    var data = entries[0];
    var label = data.rangeLabel || data.range;
    document.title = label ? (data.title + " — " + label) : data.title;
    chip.textContent = label || "";
    chip.title = data.range && data.range !== label ? label + "\n" + data.range : label || "";
    if (!sectionById.has("intro") && sectionById.has("@intro")) {
      sectionById.set("intro", sectionById.get("@intro"));
    }
  }
  renderPageHeader(pageData.header);
  document.getElementById("clear-reviewed").addEventListener("click", clearReviewed);
  addDiffMarkers();
  updateReviewed();
  updateAttention();
  walkPane.addEventListener("click", onWalkClick);
  var params = new URLSearchParams(window.location.search);
  if (params.get("autotest") === "1") {
    runAutotest(tours[0]);
  } else {
    var initial = initialSectionId();
    if (initial) {
      var section = sectionById.get(initial);
      activate(section, section.primary, true, true, true);
    }
  }
  document.documentElement.setAttribute("data-walk-ready", "1");
}

main();
