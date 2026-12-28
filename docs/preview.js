/* A local preview for pasted Firecrawl Markdown. Keep these rules in step
   with labroutes/parser.py. Treat every returned string as plain text. */
function previewRoutes(markdown, lab, url, institution = "") {
  const undergrad = /\bundergrad(?:uate)?s?\b/i;
  const other = /\b(?:graduate|doctoral|ph\.?d|master|postdoc\w*|high school)\b/i;
  const detail = /^(?:program information|financial package|dates?|location|how to apply|applications?|eligibility|(?:minimum )?requirements|qualifications|deadlines?|gpa|contact|email)\b/i;
  const outside = /\b(?:not (?:currently )?(?:enrolled )?(?:at|in)|external|visiting|outside|(?:other|another|different) (?:universit\w+|college\w*|institution\w*|schools?))\b/i;
  const local = /\b(?:internal|local|home institution|on[- ]campus students)\b/i;
  const closed = /\b(?:closed|no (?:current )?(?:openings|positions)|not (?:currently )?(?:accepting|recruiting|eligible|available|open)|do not (?:apply|email|contact)|cannot (?:accept|apply))\b/i;
  const methods = [
    ["SURE", /\bSURE\b/], ["VIP", /\bVIP\b/], ["NSF ETAP", /\bETAP\b/],
    ["Send CV", /\b(?:send|email|submit|attach)\b.{0,35}\b(?:CV|résumé|resume)(?!\w)/i],
    ["Apply online", /\b(?:apply (?:online|here|now)|application form|(?:google|online) form|fill out this application)\b/i],
    ["Email", /\be-?mail\b/i],
  ];

  function plain(line) {
    return line.replace(/!?\[([^\[\]\n]*)\]\((?:[^()\n]|\([^()\n]*\))*\)/g, "$1")
      .replace(/ ?\(\s*https?:\/\/[^\s)]+\s*\)|https?:\/\/\S+|\*\*|__/g, "")
      .trim().replace(/^(?:[-*+]|\d+\.)\s+/, "");
  }

  const name = institution.trim().replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const host = name && new RegExp("\\b" + name + "\\b", "i");
  const nonHost = name && new RegExp("\\b(?:non[- ]|not )" + name + "\\b", "i");
  const campusPrefix = name && new RegExp("^(?:for )?" + name + " ", "i");

  function plainHeading(line) {
    if (line.length > 120) return false;
    const label = campusPrefix ? line.replace(campusPrefix, "") : line;
    return /^(?:for )?(?:(?:local|visiting|external|current|prospective) )?(?:undergrad(?:uate)?s?|graduate|doctoral|ph\.?d|master[’']?s?|high school|postdoc\w*)(?: (?:students?|research(?:ers?)?|opportunities))*(?: \(.+\))?:?$/i.test(label);
  }

  function audience(title) {
    const campus = local.test(title) || (host && host.test(title));
    if (nonHost && nonHost.test(title)) return "external";
    if (outside.test(title)) {
      return campus && /\b(and|or)\b|&/i.test(title) ? "unspecified" : "external";
    }
    return campus ? "local" : "unspecified";
  }

  // Even a heading outside our scope ends the preceding group's evidence.
  const sections = [], stack = [];
  const lines = markdown.split(/\r\n?|\n/).map(line => line.trim());
  let fence = "";
  for (const [i, line] of lines.entries()) {
    if (fence) {
      if (line.startsWith(fence)) fence = "";
      continue;
    }
    if (/^(?:~~~|`{3})/.test(line)) {
      fence = line.slice(0, 3);
      continue;
    }
    if (!line || line.startsWith(">") || /^[-=]{3,}$/.test(line)) continue;
    const current = stack.at(-1)?.section;
    const atx = line.match(/^(#{1,6})\s+(.+)/);
    const bold = line.match(/^(?:[-*+]\s+)?(\*\*|__)(.+?)\1(.*)$/);
    const next = lines[i + 1] || "";
    let depth, title, tail = "";
    if (atx) {
      depth = atx[1].length;
      title = atx[2].replace(/#+$/, "");
    } else if (/^(?:={3,}|-{3,})$/.test(next)) {
      depth = next.startsWith("=") ? 1 : 2;
      title = line;
    } else if (bold && (undergrad.test(bold[2]) || other.test(bold[2]) ||
               audience(bold[2]) !== "unspecified" || !bold[3].trim() ||
               bold[2].endsWith(":") || bold[3].startsWith(":"))) {
      depth = 7;
      title = bold[2];
      tail = plain(bold[3].replace(/^[ :]+/, ""));
      if (current && detail.test(title) && !undergrad.test(title) &&
          !other.test(title) && audience(title) === "unspecified") {
        current.body.push(plain(line));
        continue;
      }
    } else if (plainHeading(line)) {
      depth = 7;
      title = line;
    } else {
      const text = plain(line);
      if (current && text) current.body.push(text);
      continue;
    }

    title = plain(title).replace(/:$/, "").trim();
    while (stack.length && stack.at(-1).depth >= depth) stack.pop();
    const parent = stack.at(-1)?.section;
    const group = audience(title);
    let section = null;
    if (!other.test(title)) {
      if (undergrad.test(title) || (parent && group !== "unspecified")) {
        if (parent) parent.subdivided = true;
        section = { heading: title, line: i + 1, audience: group, body: tail ? [tail] : [] };
        sections.push(section);
      } else if (parent && detail.test(title)) {
        section = parent;
        section.body.push(title);
      }
    }
    stack.push({ depth, section });
  }

  // Keep the whole sentence for audience checks, even when the quote is shortened.
  function sentenceRange(text, index, through, start = 0) {
    const boundary = /(?<=[.!?])\s+|\n/g;
    boundary.lastIndex = start;
    for (const br of text.matchAll(boundary)) {
      if (br.index >= through) return [start, br.index];
      if (br.index + br[0].length <= index) start = br.index + br[0].length;
    }
    return [start, text.length];
  }

  function excerpt(text, index, through = index) {
    const [start, end] = sentenceRange(text, index, through);
    const words = text.slice(start, end).trim().split(/\s+/);
    const focus = text.slice(start, index).trim().split(/\s+/).length;
    const first = Math.max(0, Math.min(focus - 12, words.length - 24));
    return words.slice(first, first + 24).join(" ").replace(/[ (]+$/, "");
  }

  function actionFor(body, group) {
    const stop = body.find(line => closed.test(line));
    if (stop) return ["Review source", excerpt(stop, stop.search(closed))];
    const waiver = /\b(?:not|never|no|optional|unnecessary|without|(?:needn|don|isn|aren)['’]t)\b[^,;]{0,48}\b(?:cv|resume|résumé)(?!\w)/i;
    const optional = /\b(?:cv|resume|résumé) (?:is )?(?:optional|unnecessary|not (?:needed|required)|isn['’]t required)\b/i;
    const candidates = body.flatMap(line => line.split(/(?<=[.!?])\s+/))
      .filter(s => !conflicts(s, group) && !waiver.test(s) && !optional.test(s));
    const hits = methods.filter(([, re]) => candidates.some(line => re.test(line)));
    if (!hits.length) return ["Review source", excerpt(body[0], 0)];
    const [label, pattern] = hits[0];
    const line = candidates.find(text => pattern.test(text));
    const conflict = hits.filter(([key]) => ["SURE", "VIP", "NSF ETAP"].includes(key)).length > 1;
    return [conflict ? "Review source" : label, excerpt(line, line.search(pattern))];
  }

  const hostStudents = name && new RegExp("\\b" + name +
    "(?:['’]s)?\\s+(?:students?|undergrad(?:uate)?s?|applicants?)\\b", "i");
  const excludedHost = name && new RegExp("\\b(?:non[- ]|not (?:currently )?(?:enrolled )?(?:at )?)" +
    name + "\\b", "gi");
  function conflicts(sentence, group) {
    if (group === "local") {
      return /\b(?:visiting|visitors?|external|other (?:universities|institutions|schools))\b/i.test(sentence);
    }
    if (group !== "external") return false;
    return /\b(?:campus|local|internal|home institution)[ -](?:only|students?|applicants?|undergrad\w*|GPA|deadline|applications?)\b/i.test(sentence) ||
      (hostStudents && hostStudents.test(sentence.replace(excludedHost, "")));
  }

  // Repeated values must agree on both the number or date and the audience.
  function fact(text, pattern, group) {
    const found = new Map();
    let start = 0, end = 0;
    for (const m of text.matchAll(pattern)) {
      const through = m.index + m[0].length;
      if (through > end) {
        [start, end] = sentenceRange(text, m.index, through, end);
        if (conflicts(text.slice(start, end), group)) return [null, null];
      }
      if (!found.has(m[1] || m[2])) found.set(m[1] || m[2], m);
      if (found.size > 1) break;
    }
    if (found.size !== 1) return [null, null];
    const [value, match] = found.entries().next().value;
    return [value, excerpt(text, match.index, match.index + match[0].length)];
  }

  const grades = /\b([0-4](?:\.\d+)?)\+?\s+(?:cumulative\s+)?GPA\b|\bGPA\s*(?:of|is|:|>=|≥)?\s*(?:at least\s+)?([0-4](?:\.\d+)?)\b/gi;
  const dates = /\b(?:deadline|apply by|applications? (?:due|close[sd]?)|due by|submit by)\s*[:\-]?\s*(?:(?:is|on|by|of)\s+)?(?:\d{1,2}:\d\d\s*[ap]\.?m\.?\s*(?:\(?[a-z]{2,4}\)?\s+)?)?(\d{4}-\d{2}-\d{2}|\d{1,2}\/\d{1,2}\/\d{2,4}|(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?)\b/gi;
  return sections.filter(s => s.body.length && !s.subdivided).map(s => {
    const [action, evidence] = actionFor(s.body, s.audience);
    const text = s.body.join("\n");
    const [gpa, gpa_evidence] = fact(text, grades, s.audience);
    const [deadline, deadline_evidence] = fact(text, dates, s.audience);
    return { lab, url, institution, heading: s.heading, line: s.line, audience: s.audience,
      action, evidence, gpa, gpa_evidence, deadline, deadline_evidence };
  });
}

if (typeof module !== "undefined") module.exports = { previewRoutes };
