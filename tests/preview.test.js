const test = require("node:test");
const assert = require("node:assert/strict");
const { previewRoutes } = require("../docs/preview.js");
const sources = require("../examples/sources.json");
const catalog = require("../docs/catalog.json");

const preview = text => previewRoutes(text, "Lab", "https://example.edu/", "Georgia Tech");
const visitor = text => previewRoutes("## Visiting undergraduates\n" + text,
  "Lab", "https://example.edu/", "State University")[0];

test("a campus GPA mentioned under a visitor heading stays off the visitor route", () => {
  const row = visitor("The 3.5 GPA minimum applies only to State University students. " +
    "Visiting students have no GPA minimum. Apply online.");
  assert.equal(row.audience, "external");
  assert.equal(row.gpa, null);
  assert.equal(row.gpa_evidence, null);
  assert.equal(row.action, "Apply online");
});

test("a campus deadline does not override year-round visitor applications", () => {
  const row = visitor("The campus deadline is January 15, 2027. " +
    "Visiting students may apply year-round. Apply online.");
  assert.equal(row.deadline, null);
  assert.equal(row.deadline_evidence, null);
  assert.equal(row.action, "Apply online");
});

test("a negated CV instruction does not replace the actual application method", () => {
  const row = visitor("You do not need to send a CV. Apply online.");
  assert.equal(row.action, "Apply online");
  assert.equal(row.evidence, "Apply online.");
  assert.equal(visitor("You do not need to send a CV.").action, "Review source");
  assert.equal(visitor("It is optional to send a CV. Apply here.").action, "Apply online");
  assert.equal(visitor("You don’t have to email your résumé. Apply here.").action, "Apply online");
  assert.equal(visitor("Please send a CV.").action, "Send CV");
  assert.equal(visitor("Send your résumé.").action, "Send CV");
});

test("a different optional item or time limit does not waive a CV", () => {
  for (const text of ["Send a CV and an optional cover letter.", "Send a CV no later than March 5.",
                      "Please send your CV, not a transcript."]) {
    const row = visitor(text + " Email the lab for questions.");
    assert.equal(row.action, "Send CV");
    assert.equal(row.evidence, text);
  }
});

test("methods follow student groups, while visiting campus is a location", () => {
  const row = visitor("State University students must send a CV. Visiting students apply online. " +
    "Visit our campus and apply by March 4.");
  assert.equal(row.action, "Apply online");
  assert.equal(row.deadline, "March 4");
  const [local] = preview("## Georgia Tech undergraduates\nVisitors must send a CV. Email the lab.");
  assert.equal(local.action, "Email");
  assert.equal(visitor("Campus students must send a CV.").action, "Review source");
});

test("check the full sentence for conflicting groups and preserve unrelated fields", () => {
  const row = visitor("Minimum GPA: 3.2 " + "word ".repeat(30) +
    "applies only to State University’s students. Apply by May 3.");
  assert.equal(row.gpa, null);
  assert.equal(row.deadline, "May 3");
  const [home] = preview("## Georgia Tech undergraduates\n" +
    "Visitors must apply by March 4. GPA: 3.0.");
  assert.equal(home.deadline, null);
  assert.equal(home.gpa, "3.0");
});

test("negative affiliation and casual host mentions do not assign campus status", () => {
  const row = visitor("Non-State University students need a 3.2 GPA. " +
    "Apply by April 2 to join the State University lab.");
  assert.equal(row.gpa, "3.2");
  assert.equal(row.deadline, "April 2");
});

test("check later mentions of the same value for conflicting audiences", () => {
  const row = visitor("Minimum GPA: 3.2. The 3.2 GPA is for campus students only.");
  assert.equal(row.gpa, null);
  assert.equal(row.gpa_evidence, null);
  assert.equal(visitor("Minimum GPA: 3.2. 3.2 GPA required.").gpa, "3.2");
});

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
