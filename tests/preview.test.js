const test = require("node:test");
const assert = require("node:assert/strict");
const { previewRoutes } = require("../docs/preview.js");
const sources = require("../examples/sources.json");
const catalog = require("../docs/catalog.json");

const preview = text => previewRoutes(text, "Lab", "https://example.edu/", "Georgia Tech");

test("pasted samples agree with the Python catalog", () => {
  const actual = sources.flatMap(s => previewRoutes(s.markdown, s.lab, s.url, s.institution));
  const project = ({ lab, audience, heading, line, action, gpa, deadline, evidence }) =>
    ({ lab, audience, heading, line, action, gpa, deadline, evidence });
  assert.deepEqual(actual.map(project), catalog.routes.map(project));
});

test("bold labels isolate GPA, direction, and application deadline", () => {
  const [guest, home] = preview([
    "**Undergraduate Students (not at Georgia Tech)**: Apply via SURE.",
    "**Deadline:** February 15, 2027.",
    "**Georgia Tech undergraduates**",
    "Hold a 3.5 GPA or better. Send a CV.",
    "**Graduate students**: Deadline is March 1, 2027.",
  ].join("\r\n"));
  assert.equal(guest.audience, "external");
  assert.equal(guest.deadline, "February 15, 2027");
  assert.equal(guest.deadline_evidence, "Deadline: February 15, 2027.");
  assert.equal(guest.gpa, null);
  assert.equal(guest.gpa_evidence, null);
  assert.equal(home.deadline, null);
  assert.equal(home.gpa, "3.5");
  assert.equal(home.gpa_evidence, "Hold a 3.5 GPA or better.");
  assert.equal(home.evidence, "Send a CV.");
});

test("nested audience sections replace the generic parent", () => {
  const rows = preview("## Undergraduates\nRead on.\n### Other institutions\n" +
    "#### Eligibility\nGPA: 3.1\n### Georgia Tech students\nUse VIP.\n" +
    "## Graduate students\nMinimum GPA: 3.8");
  assert.deepEqual(rows.map(r => [r.line, r.audience, r.gpa]),
    [[3, "external", "3.1"], [6, "local", null]]);
});

test("a plain heading ends the prior section", () => {
  const rows = preview("Visiting undergraduates\nApply online.\nGeorgia Tech undergraduates\n" +
    "Send CV.\nPh.D students\nGPA: 3.8");
  assert.deepEqual(rows.map(r => [r.audience, r.action, r.gpa]),
    [["external", "Apply online", null], ["local", "Send CV", null]]);
});

test("conflicting facts and programs require source review", () => {
  const [row] = preview("Undergraduates\n---\nVIP or SURE. 3.1 GPA. 3.5 GPA.\n" +
    "Apply by June 1. Deadline: July 1.");
  assert.equal(row.action, "Review source");
  assert.equal(row.deadline, null);
  assert.equal(row.gpa_evidence, null);
});

test("a closure overrides program names and links cannot supply facts", () => {
  const [row] = preview("### Undergrads\nJoin VIP. Applications are closed.");
  assert.equal(row.evidence, "Applications are closed.");
  assert.equal(row.action, "Review source");
  const [link] = preview("## Undergraduates\n[More](https://example.edu/SURE/2027)");
  assert.equal(link.action, "Review source");
  assert.equal(link.evidence, "More");
});

test("ignore fenced, quoted, graduate, high school and unrelated material", () => {
  assert.deepEqual(preview("~~~\n## Undergraduates\nApply here\n~~~\n" +
    "> ## Undergraduates\n## Graduate Students\nApply now.\n**High school**: Email us."), []);
});

test("a nested REU deadline survives detail headings but excludes postgraduate dates", () => {
  const [row] = preview("# Research for Undergraduates\n## Program Information\n" +
    "**Dates**\nJune to August\n**Location**\nCampus\n**Financial Package**\n" +
    "Application deadline is 11:59 p.m. (EST) March 21, 2027.\n" +
    "**How to Apply**\nApply via ETAP.\n**Dates for graduate students**\nApply by May 1.");
  assert.equal(row.deadline, "March 21, 2027");
  assert.equal(row.action, "NSF ETAP");
  assert.equal(row.audience, "unspecified");
});
