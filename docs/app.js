"use strict";

// Rendering is deliberately text-only. Even imported page excerpts are untrusted.
const $ = id => document.getElementById(id);
const all = selector => Array.from(document.querySelectorAll(selector));
const labels = {external: "Visiting student", local: "Campus student", unspecified: "Audience unspecified"};
const actions = {SURE: "SURE summer program", VIP: "VIP program", "Send CV": "Send a CV", "NSF ETAP": "NSF ETAP application"};
const storeKey = "labroutes:saved:v1";
const items = [];
let selected, route, filter = "all", savedOnly = false, saved = new Set(), timer;
try {
  const restored = JSON.parse(localStorage.getItem(storeKey));
  if (Array.isArray(restored)) saved = new Set(restored.filter(key => typeof key === "string"));
} catch { /* Local storage is optional. */ }

function el(tag, cls, text) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
}
function button(cls, text, task) {
  const b = el("button", cls, text);
  b.onclick = task;
  return b;
}
function pressed(node, on) { node.setAttribute("aria-pressed", String(on)); }
function notify(message) {
  clearTimeout(timer);
  $("toast").textContent = message;
  $("toast").hidden = false;
  timer = setTimeout(() => { $("toast").hidden = true; }, 3000);
}
function addRows(rows, kind, when) {
  const groups = new Map();
  for (const r of rows) {
    const id = JSON.stringify([r.lab, r.institution, r.url]);
    if (!groups.has(id)) {
      groups.set(id, {id, kind, when, lab:r.lab, url:r.url, institution:r.institution, topic:r.topic, routes:[]});
    }
    groups.get(id).routes.push(r);
  }
  for (const item of groups.values()) {
    if (kind !== "Example") item.id = "temp:" + items.length;
    item.routes.sort((a,b) => Number(b.audience === "external") - Number(a.audience === "external"));
    items.push(item);
  }
  return groups.values().next().value;
}
function matchingRoutes(item) {
  return item.routes.filter(r => filter === "all" || r.audience === filter);
}
function visibleItems() {
  const terms = $("query").value.toLowerCase().trim().split(/\s+/);
  return items.filter(item => {
    if (savedOnly && !saved.has(item.id)) return false;
    const options = matchingRoutes(item);
    const text = [item.lab, item.institution, item.topic, ...options.map(r => r.action)].join(" ").toLowerCase();
    return options.length && terms.every(term => text.includes(term));
  });
}
function toggleSaved() {
  const id = selected.id;
  if (saved.has(id)) saved.delete(id);
  else saved.add(id);
  let message = !saved.has(id) ? "Removed from saved labs" :
    selected.kind === "Example" ? "Lab saved on this device" : "Saved for this session. Export to keep it.";
  try { localStorage.setItem(storeKey, JSON.stringify([...saved].filter(k => !k.startsWith("temp:")))); }
  catch { message = "Storage unavailable. Export your list before reloading."; }
  notify(message);
  render();
  ($("saveLab") || $("saved")).focus({preventScroll:true});
}
function showDetail() {
  const detail = $("detail");
  detail.replaceChildren();
  if (!selected) {
    const empty = el("div", "empty");
    empty.append(el("strong", "", savedOnly ? "No saved labs in this view" : "No labs found"),
      el("p", "", savedOnly ? "Explore a lab and select Save to keep it here." : "Try a different search or add your own lab."),
      button("link","Show all labs",() => reset()));
    detail.append(empty);
    return;
  }
  const s = selected;
  const panel = el("div","inner");
  const top = el("div","topline");
  const title = el("div");
  title.append(el("span","cap",s.institution),el("h2","",s.lab),el("div","meta",s.topic || s.kind));
  const isSaved = saved.has(s.id);
  const save = button("secondary", isSaved ? "✓ Saved" : "Save lab",toggleSaved);
  save.id = "saveLab";
  pressed(save,isSaved);
  top.append(title,save);
  const options = el("div","routes");
  options.setAttribute("role","group");
  options.setAttribute("aria-label","Compare student routes");
  for (const [index,r] of s.routes.entries()) {
    const b = button("route " + r.audience,"",() => {
      route = r;
      showDetail();
      all(".route")[index].focus({preventScroll:true});
    });
    const label = el("span","routename");
    label.append(el("span","route-dot"),document.createTextNode(labels[r.audience]));
    b.append(label,el("strong","",Object.hasOwn(actions, r.action) ? actions[r.action] : r.action));
    pressed(b,r === route);
    options.append(b);
  }
  const stats = el("dl","metadata");
  for (const [field,value] of [["GPA mentioned",route.gpa],["Application deadline",route.deadline]]) {
    const cell = el("div");
    cell.append(el("dt","",field),el("dd",value ? "" : "unknown",value || "Unknown for this group"));
    stats.append(cell);
  }
  const tip = el("div","explain");
  tip.append(el("h3","","What to check"),el("p","",route.note ||
    "Read the full instructions for this student group. Check eligibility, funding, and dates directly with the program."));
  const source = el("div","sourcebox");
  source.append(el("div","sourceLabel",s.kind === "Example" ? "Source excerpt" : "Extracted text"));
  for (const snippet of new Set([route.evidence,route.gpa_evidence,route.deadline_evidence].filter(Boolean))) {
    source.append(el("blockquote","",snippet));
  }
  source.append(el("p","",route.heading + " · " + (s.kind === "Example" ? "Example line " : "Line ") + route.line));
  const links = el("div","buttonline");
  const a = el("a","primary","View source ↗");
  a.href = s.url;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  a.title = s.url;
  if (s.kind !== "Example") a.textContent = "Open " + new URL(s.url).hostname + " ↗";
  const scan = button("textlink","Scan with Firecrawl",() => openDialog("scan",s));
  links.append(a,scan);
  panel.append(top,options,stats,tip,source,links);
  const caption = s.kind === "Example" ? "Reviewed example · " + s.when : s.kind + " · " + s.when;
  detail.append(panel,el("div","detailfooter", caption + " · Verify current openings and eligibility at the source."));
}
function render() {
  const results = visibleItems();
  if (!results.includes(selected)) selected = results[0];
  if (!selected || !selected.routes.includes(route)) route = selected && matchingRoutes(selected)[0];
  $("list").replaceChildren();
  for (const item of results) {
    const b = button("labcard","",() => {
      selected = item;
      route = matchingRoutes(item)[0];
      all(".labcard").forEach(n => pressed(n,n===b));
      showDetail();
      if (matchMedia("(max-width:700px)").matches) b.scrollIntoView({block:"nearest",inline:"nearest"});
    });
    pressed(b,item === selected);
    const chev = el("span","chevron","›");
    chev.setAttribute("aria-hidden","true");
    b.append(el("span","school",item.institution),el("strong","",item.lab),
      el("span","topic",item.topic || item.kind),chev);
    $("list").append(b);
  }
  const count = items.filter(i => saved.has(i.id)).length;
  $("saveCount").textContent = count;
  $("export").disabled = !count;
  $("count").textContent = results.length + (results.length===1 ? " lab" : " labs") + " · " +
    results.reduce((sum,i) => sum + matchingRoutes(i).length,0) + " matching route" +
    (results.length === 1 && matchingRoutes(results[0]).length === 1 ? "" : "s");
  $("reset").hidden = !$("query").value && filter === "all";
  pressed($("browse"),!savedOnly);
  pressed($("saved"),savedOnly);
  all("[data-filter]").forEach(b => pressed(b,b.dataset.filter === filter));
  showDetail();
}
function reset(only = false) {
  savedOnly = only;
  filter = "all";
  $("query").value = "";
  selected = route = null;
  render();
}
$("query").oninput = render;
$("browse").onclick = () => reset();
$("saved").onclick = () => reset(true);
$("reset").onclick = () => reset(savedOnly);
for (const b of all("[data-filter]")) b.onclick = () => {
  filter = b.dataset.filter;
  route = null;
  render();
};
$("export").onclick = () => {
  const rows = items.filter(i => saved.has(i.id)).flatMap(i => i.routes);
  if (!rows.length) return;
  const data = {schema:1, captured_at:new Date().toISOString(), change_status:null, routes:rows};
  const url = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));
  const a = el("a");
  a.download = "labroutes.snapshot.json";
  a.href = url;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
};

// Imported content only lives in memory. Only safe, printable text reaches the DOM.
function validUrl(value) {
  const error = new Error("Use a public HTTP or HTTPS page without credentials.");
  let url;
  try { url = new URL(value); } catch { throw error; }
  if (!["http:","https:"].includes(url.protocol) || url.username || url.password ||
      !url.hostname.includes(".") || !/[a-z]$/i.test(url.hostname) || /\.(local|internal|localhost|lan|home)$/i.test(url.hostname)) throw error;
  url.hash = "";
  return url.href;
}
function readFields() {
  const lab = $("lab").value.trim(), institution = $("institution").value.trim();
  if (!lab || !institution) throw new Error("Add the lab name and its host school.");
  return {lab,institution,url:validUrl($("url").value.trim())};
}
function error(e) { $("feedback").textContent = e.message; }
function clearCommand() {
  $("feedback").textContent = "";
  $("command").hidden = $("copy").hidden = true;
  $("command").textContent = "";
}
function mode(name) {
  for (const b of all("[data-mode]")) {
    const on = name === b.dataset.mode;
    pressed(b,on);
    $(b.dataset.mode+"Input").hidden = !on;
  }
  $("common").hidden = name === "file";
  clearCommand();
}
function openDialog(initial, item) {
  for (const id of ["lab","institution","url","markdown","file"]) $(id).value = item?.[id] || "";
  mode(initial);
  $("dialog").showModal();
}
function displayRows(rows, kind, when) {
  if (!rows.length) throw new Error("No undergraduate sections found. Try a heading like ## Visiting undergraduate students with instructions on the next line.");
  route = null;
  selected = addRows(rows,kind,when);
  savedOnly = false;
  filter = "all";
  $("query").value = "";
  render();
  $("dialog").close();
  const active = document.querySelector(".labcard[aria-pressed=true]");
  active?.scrollIntoView({block:"nearest",inline:"nearest"});
  $("detail").focus();
  notify("Added " + rows.length + (rows.length === 1 ? " route" : " routes") + " for this session");
}
$("add").onclick = $("start").onclick = () => openDialog("text");
$("close").onclick = () => $("dialog").close();
$("common").oninput = clearCommand;
for (const b of all("[data-mode]")) b.onclick = () => mode(b.dataset.mode);
$("example").onclick = () => {
  $("lab").value = "Sample Robotics Lab";
  $("institution").value = "State University";
  $("url").value = "https://example.org/robotics";
  $("markdown").value = "## State University undergraduates\nMinimum GPA: 3.5. Send your CV.\n\n## Visiting undergraduates\nApply online. Deadline: February 1, 2027.";
  clearCommand();
};
$("parse").onclick = () => {
  try {
    const {lab,url,institution} = readFields();
    const rows = previewRoutes($("markdown").value,lab,url,institution);
    if (rows.length > 100) throw new Error("Paste a smaller section with fewer than 100 routes.");
    displayRows(rows,"Text preview","Unverified input");
  } catch (e) { error(e); }
};
$("generate").onclick = () => {
  try {
    const {lab,url,institution} = readFields();
    // Restricted alphabet for a copyable Bash/PowerShell command. No key in the page.
    if (![lab,institution].every(v => /^[\p{L}\p{N} .,_&()-]+$/u.test(v)) || /['\u2018\u2019\u201a\u201b]/.test(url)) {
      throw new Error("Use simple names and a URL without quotes to build a terminal command.");
    }
    $("command").textContent = "python -m labroutes scan '" + url + "' --lab '" + lab +
      "' --institution '" + institution + "' --out lab.snapshot.json";
    $("command").hidden = $("copy").hidden = false;
    $("feedback").textContent = "";
  } catch (e) { error(e); }
};
$("copy").onclick = async () => {
  try {
    await navigator.clipboard.writeText($("command").textContent);
    $("copy").textContent="Copied";
    setTimeout(() => { $("copy").textContent="Copy command"; },1800);
  } catch { error(new Error("Select the command and copy it manually.")); }
};
function cleanRow(r) {
  const invalid = new Error("This file contains an invalid LabRoutes entry.");
  if (!r || typeof r.audience !== "string" || !Object.hasOwn(labels,r.audience) || !Number.isInteger(r.line) || r.line < 1) throw invalid;
  const row = {line:r.line, audience:r.audience};
  for (const field of ["lab","institution","url","heading","action","evidence","gpa","deadline","gpa_evidence","deadline_evidence"]) {
    const value = r[field];
    if (value == null && ["gpa","deadline","gpa_evidence","deadline_evidence"].includes(field)) row[field] = null;
    else if (typeof value === "string" && value.trim() && value.length <= 3000) row[field] = value;
    else throw invalid;
  }
  row.url = validUrl(row.url);
  return row;
}
$("import").onclick = async () => {
  try {
    const f = $("file").files[0];
    if (!f || f.size > 1000000) throw new Error("Choose a JSON snapshot up to 1 MB.");
    const obj = JSON.parse(await f.text());
    if (obj?.schema !== 1 || !Array.isArray(obj.routes) || obj.routes.length > 100) {
      throw new Error("Expected a LabRoutes schema 1 file with up to 100 routes.");
    }
    displayRows(obj.routes.map(cleanRow),"Imported snapshot","Verify with source");
  } catch(e) { error(e instanceof SyntaxError ? new Error("Could not read this JSON file.") : e); }
};
async function loadCatalog() {
  const response = await fetch("catalog.json");
  if (!response.ok) throw new Error("Catalog unavailable");
  const data = await response.json();
  addRows(data.routes,"Example",data.captured_at);
  render();
}
loadCatalog().catch(() => {
  $("count").textContent="Examples unavailable. Try Add a lab.";
  showDetail();
});
