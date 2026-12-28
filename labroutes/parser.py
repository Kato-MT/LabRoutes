"""Conservative section-scoped extraction from Firecrawl Markdown."""

from __future__ import annotations

from dataclasses import dataclass, field
import re


_UNDERGRAD = re.compile(r"\bundergrad(?:uate)?s?\b", re.I)
_OTHER = re.compile(r"\b(?:graduate|doctoral|ph\.?d|master|postdoc\w*|high school)\b", re.I)
_EXTERNAL = re.compile(
    r"\b(?:not (?:currently )?(?:enrolled )?(?:at|in)|external|visiting|outside|"
    r"(?:other|another|different) (?:universit\w+|college\w*|institution\w*|schools?))\b", re.I
)
_LOCAL = re.compile(r"\b(?:internal|local|home institution|on[- ]campus students)\b", re.I)
_PLAIN_LABEL = re.compile(
    r"(?:for )?(?:(?:local|visiting|external|current|prospective) )?"
    r"(?:undergrad(?:uate)?s?|graduate|doctoral|ph\.?d|master[’']?s?|high school|postdoc\w*)"
    r"(?: (?:students?|research(?:ers?)?|opportunities))*(?: \(.+\))?:?", re.I
)
_DETAIL = re.compile(
    r"^(?:program information|financial package|dates?|location|how to apply|application(?:s| process| instructions)?|eligibility|"
    r"(?:minimum )?requirements|qualifications|deadlines?|(?:minimum )?gpa|contact|email)\b", re.I
)
_CLOSED = re.compile(
    r"\b(?:closed|no (?:current )?(?:openings|positions)|not (?:currently )?"
    r"(?:accepting|recruiting|eligible|available|open)|do not (?:apply|email|contact)|"
    r"cannot (?:accept|apply))\b", re.I
)
_GPA = re.compile(
    r"\b([0-4](?:\.\d+)?)\+?\s+(?:cumulative\s+)?GPA\b|"
    r"\bGPA\s*(?:of|is|:|>=|≥)?\s*(?:at least\s+)?([0-4](?:\.\d+)?)\b", re.I
)
_DATE = (
    r"(?:\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4}|"
    r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|"
    r"Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)"
    r"\.?\s+\d{1,2}(?:st|nd|rd|th)?(?:,?\s+\d{4})?)"
)
_DEADLINE = re.compile(
    r"\b(?:deadline|apply by|applications? (?:due|close[sd]?)|due by|submit by)"
    r"\s*[:\-]?\s*(?:(?:is|on|by|of)\s+)?"
    r"(?:\d{1,2}:\d\d\s*[ap]\.?m\.?\s*(?:\(?[a-z]{2,4}\)?\s+)?)?(" + _DATE + r")\b", re.I
)
_METHODS = (
    ("SURE", re.compile(r"\bSURE\b")),
    ("VIP", re.compile(r"\bVIP\b")),
    ("NSF ETAP", re.compile(r"\bETAP\b")),
    ("Send CV", re.compile(r"\b(?:send|email|submit|attach)\b.{0,35}\b(?:CV|résumé|resume)\b", re.I)),
    ("Apply online", re.compile(r"\b(?:apply (?:online|here|now)|application form|"
                                r"(?:google|online) form|fill out this application)\b", re.I)),
    ("Email", re.compile(r"\be-?mail\b", re.I)),
)


def _plain(line: str) -> str:
    """Keep link labels. A URL containing a date or program name isn't evidence."""
    line = re.sub(r"!?\[([^]\n]*)\]\((?:[^()\n]|\([^()\n]*\))*\)", r"\1", line)
    line = re.sub(r"\(\s*https?://[^\s)]+\s*\)|https?://\S+|\*\*|__", "", line)
    line = re.sub(r" +([.,])", r"\1", line)
    return re.sub(r"^(?:[-*+]|\d+\.)\s+", "", line.strip()).strip()


def _audience(heading: str, institution: str) -> str:
    name = re.escape(institution)
    named = institution and re.search(r"\b" + name + r"\b", heading, re.I)
    if named and re.search(r"\b(?:non[- ]|not )" + name + r"\b", heading, re.I):
        return "external"
    if _EXTERNAL.search(heading):
        if (_LOCAL.search(heading) or named) and re.search(r"\b(and|or)\b|&", heading, re.I):
            return "unspecified"
        return "external"
    if _LOCAL.search(heading) or named:
        return "local"
    return "unspecified"


@dataclass
class _Section:
    heading: str
    line: int
    audience: str
    body: list[str] = field(default_factory=list)
    subdivided: bool = False


def _sections(markdown: str, institution: str) -> list[_Section]:
    """Track heading depth so siblings cannot inherit one another's facts."""
    sections: list[_Section] = []
    stack: list[tuple[int, _Section | None]] = []
    fence = ""
    host = re.compile(r"^(?:for )?" + re.escape(institution) + " ", re.I) if institution else None
    lines = markdown.splitlines()
    for i, raw in enumerate(lines):
        line = raw.strip()
        if fence:
            if line.startswith(fence):
                fence = ""
            continue
        if line.startswith(("~~~", "```")):
            fence = line[:3]
            continue
        if not line or line.startswith(">"):
            continue
        atx = re.match(r"^(#{1,6})\s+(.+)", line)
        bold = re.match(r"^(?:[-*+]\s+)?(\*\*|__)(.+?)\1(.*)$", line)
        underline = i + 1 < len(lines) and re.fullmatch(r"={3,}|-{3,}", lines[i + 1].strip())
        current = stack[-1][1] if stack else None
        tail = ""
        if atx:
            depth, title = len(atx[1]), atx[2].rstrip("# ")
        elif underline:
            depth, title = (1 if lines[i + 1].startswith("=") else 2), line
        elif bold and (
            _UNDERGRAD.search(bold[2]) or _OTHER.search(bold[2])
            or _audience(bold[2], institution) != "unspecified"
            or not bold[3].strip(" :") or bold[2].endswith(":")
            or bold[3].startswith(":")
        ):
            depth, title, tail = 7, bold[2], bold[3].lstrip(" :")
            if (_DETAIL.search(title) and current and not _UNDERGRAD.search(title)
                    and not _OTHER.search(title) and _audience(title, institution) == "unspecified"):
                current.body.append(_plain(line))
                continue
        elif len(line) <= 120 and _PLAIN_LABEL.fullmatch(host.sub("", line) if host else line):
            depth, title = 7, line
        else:
            text = _plain(line)
            if current and text and not re.fullmatch(r"[-=]{3,}", text):
                current.body.append(text)
            continue

        title = _plain(title).rstrip(": ")
        while stack and stack[-1][0] >= depth:
            stack.pop()
        parent = stack[-1][1] if stack else None
        audience = _audience(title, institution)
        section = None
        if not _OTHER.search(title):
            if _UNDERGRAD.search(title) or (parent and audience != "unspecified"):
                if parent:
                    parent.subdivided = True
                section = _Section(title, i + 1, audience)
                sections.append(section)
                if tail:
                    section.body.append(_plain(tail))
            elif parent and _DETAIL.search(title):
                section = parent
                section.body.append(title)
        stack.append((depth, section))

    return [s for s in sections if s.body and not s.subdivided]


_BREAK = re.compile(r"(?<=[.!?])\s+|\n")


def _bounds(line: str, focus: int, through: int = 0, start: int = 0) -> tuple[int, int]:
    """Keep the entire matched span together, including dates with abbreviations."""
    end = len(line)
    for boundary in _BREAK.finditer(line, start):
        if boundary.start() >= max(focus, through):
            end = boundary.start()
            break
        if boundary.end() <= focus:
            start = boundary.end()
    return start, end


def _excerpt(line: str, focus: int, through: int = 0) -> str:
    """Quote the relevant sentence, keeping the matched phrase in long lines."""
    start, end = _bounds(line, focus, through)
    words = line[start:end].split()
    anchor = len(line[start:focus].split())
    offset = max(0, min(anchor - 12, len(words) - 24))
    return " ".join(words[offset:offset + 24]).rstrip(" (")


_WAIVED_CV = re.compile(
    r"\b(?:not|never|no|optional|unnecessary|without|(?:needn|don|isn|aren)['’]t)\b"
    r"[^,;]{0,48}\b(?:CV|resume|résumé)\b|"
    r"\b(?:CV|resume|résumé) (?:is )?(?:optional|unnecessary|not (?:needed|required)|isn['’]t required)\b", re.I
)


def _action(body: list[str], audience: str, institution: str) -> tuple[str, str]:
    for line in body:
        if match := _CLOSED.search(line):
            return "Review source", _excerpt(line, match.start())
    # A waiver concerns the CV, not an optional item later in the same sentence.
    sentences = [
        s for line in body for s in _BREAK.split(line)
        if not _conflict(s, audience, institution) and not _WAIVED_CV.search(s)
    ]
    hits = []
    for label, pattern in _METHODS:
        for line in sentences:
            if match := pattern.search(line):
                hits.append((label, _excerpt(line, match.start())))
                break
    if not hits:
        return "Review source", _excerpt(body[0], 0)
    programs = {label for label, _ in hits} & {"SURE", "VIP", "NSF ETAP"}
    if len(programs) > 1:
        return "Review source", hits[0][1]
    return hits[0]


def _conflict(sentence: str, audience: str, institution: str) -> bool:
    """Withhold a fact when its own sentence points to a different audience."""
    if audience == "local":
        return bool(re.search(r"\b(?:visiting|visitors?|external|other (?:universities|institutions|schools))\b",
                              sentence, re.I))
    if audience != "external":
        return False
    if re.search(r"\b(?:campus|local|internal|home institution)[ -]"
                 r"(?:only|students?|applicants?|undergrad\w*|GPA|deadline|applications?)\b", sentence, re.I):
        return True
    if not institution:
        return False
    host = re.escape(institution)
    text = re.sub(r"\b(?:non[- ]|not (?:currently )?(?:enrolled )?(?:at )?)" + host + r"\b",
                  "", sentence, flags=re.I)
    return bool(re.search(r"\b" + host + r"(?:['’]s)?\s+(?:students?|undergrad(?:uate)?s?|applicants?)\b",
                          text, re.I))


def _fact(pattern: re.Pattern, body: str, audience: str, institution: str) -> tuple[str | None, str | None]:
    """Only report an unambiguous fact and preserve its matching passage."""
    values = {}
    end = 0
    for match in pattern.finditer(body):
        if match.end() > end:
            start, end = _bounds(body, match.start(), match.end(), end)
            if _conflict(body[start:end], audience, institution):
                return None, None
        # GPA can appear on either side of the number. Only one group matches.
        value = next(group for group in match.groups() if group)
        values.setdefault(value, match)
        if len(values) > 1:
            return None, None
    if not values:
        return None, None
    value, match = next(iter(values.items()))
    return value, _excerpt(body, match.start(), match.end())


def parse_routes(markdown: str, *, lab: str, url: str, institution: str = "") -> list[dict]:
    """Extract explicit undergraduate sections. 'line' is the 1-based heading line.

    The institution is the lab's university. Missing details stay unknown.
    """
    rows = []
    for section in _sections(markdown, institution.strip()):
        action, evidence = _action(section.body, section.audience, institution.strip())
        body = "\n".join(section.body)
        gpa, gpa_evidence = _fact(_GPA, body, section.audience, institution.strip())
        deadline, deadline_evidence = _fact(_DEADLINE, body, section.audience, institution.strip())
        rows.append(dict(
            lab=lab, url=url, audience=section.audience, heading=section.heading,
            line=section.line, action=action, evidence=evidence,
            gpa=gpa, deadline=deadline,
            gpa_evidence=gpa_evidence, deadline_evidence=deadline_evidence,
        ))
    return rows
