"""Reading the education section: each piece is recognised as a school, a degree, a place, a
date or an extra (honors, GPA), so "BA Economics, State University" and "State University /
BA Economics" come out the same. Extras stay with the degree; nothing is dropped."""

import re

from .experience import _EDGES, _SEPARATORS_RE, _TRAILING_PLACE_RE, DATE_POINT, DATE_RANGE_RE, SINGLE_DATE_RE, is_place
from .models import Education

# Spelled-out degrees anywhere in a piece; abbreviations only at its start, so "Boston, MA" is not a Master of Arts.
_DEGREE_RE = re.compile(
    r"\b(?i:bachelor|bachelors|master|masters|doctor|doctorate|associate|associates|diploma|certificate|"
    r"certification|baccalaureate|ged|undergraduate|postgraduate|ph\.?\s?d|juris)\b"
    r"|^(?:[BM]\.?\s?(?:A|S|Sc|Ed|Eng|Tech|Com|Arch|Phil|FA|BA|PH|PA|SW|SN|S\.?N|S\.?W|B\.?A|F\.?A|P\.?H|P\.?A)|A\.?\s?A\.?(?:\s?S)?|"
    r"A\.?S|A\.?S\.?N|A\.?D\.?N|J\.?D|M\.?D|D\.?O|D\.?D\.?S|Ed\.?D|D\.?N\.?P|D\.?B\.?A|LL\.?[BM]|HND|BBA|BSBA|GCSEs?|A[- ]Levels?)\b\.?(?![\w&])"
)
_SCHOOL_RE = re.compile(
    r"\b(?:university|universit\w+|universidad\w*|college|institute|school|academy|polytechnic|seminary|conservatory|bootcamp|"
    r"mit|caltech|(?:georgia|virginia|texas) tech|(?:penn|ohio|michigan) state|ucla|nyu|usc|suny|cuny|uc (?=[a-z])|"
    r"coursera|edx|udacity|udemy|general assembly)\b", re.IGNORECASE
)
_EXTRA_RE = re.compile(
    r"\b(?:gpa|cum laude|honou?rs|dean['’]s list|coursework|courses?|minor|thesis|dissertation|scholar\w*|awards?|activities|"
    r"concentration|specialization|emphasis|distinction|phi beta kappa|valedictorian)\b|^\d\.\d+\b", re.IGNORECASE
)
_EXPECTED = r"(?:expected|graduated|graduation|anticipated|class of)\s*:?\s*"
_LEADING_DATE_RE = re.compile(rf"(?:{_EXPECTED})?({DATE_POINT})\b", re.IGNORECASE)
_FROM_RE = re.compile(r"\s+(?:from|at)\s+(?=(?:the\s+)?[A-Z])")


def _kind(piece: str) -> str:
    if _DEGREE_RE.search(piece):
        return "degree"
    if _SCHOOL_RE.search(piece):
        return "school"
    return "extra" if _EXTRA_RE.search(piece) else ""


def _pieces(text: str) -> list:
    """(kind, text) for each part of one line; a comma only separates parts of different kinds."""
    out = []
    for chunk in _SEPARATORS_RE.split(text):
        for part in _FROM_RE.split(chunk) if _kind(chunk) == "degree" else [chunk]:
            part, place = part.strip(_EDGES) if part.count("(") != part.count(")") else part.strip(" \t|,;:-–—·•"), ""
            if not part:
                continue
            if is_place(part) and not _kind(part):
                out.append(("place", part))
                continue
            trailing = _TRAILING_PLACE_RE.match(part)
            if trailing and not _kind(trailing.group(2).split(",")[0]):
                part, place = trailing.group(1).strip(" ,"), trailing.group(2)
            if _kind(part) == "extra":  # "Relevant coursework: a, b, c" is one piece
                out.append(("extra", part))
            else:
                segments = re.split(r",\s+(?![^(]*\))", part)
                skip = False
                for i, segment in enumerate(segments):
                    if skip:
                        skip = False
                        continue
                    kind = _kind(segment)
                    pair = ", ".join(segments[i:i + 2])
                    if not kind and i + 1 < len(segments) and is_place(pair):
                        out.append(("place", pair))
                        skip = True
                    elif i and out and (not kind or kind == out[-1][0]) and out[-1][0] != "place":
                        out[-1] = (out[-1][0], f"{out[-1][1]}, {segment}")
                    else:
                        out.append((kind, segment))
            if place:
                out.append(("place", place))
    return out


def parse_education(lines: list, is_bullet, strip_bullet) -> list:
    entries: list = []

    def current(new: bool = False) -> dict:
        if new or not entries:
            entries.append({"school": "", "degree": "", "place": "", "dates": "", "extras": []})
        return entries[-1]

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        bullet = is_bullet(line)
        line = strip_bullet(line) if bullet else line
        if entries and not bullet and line[0].islower():  # the rest of a wrapped line
            e = entries[-1]
            if e["extras"]:
                e["extras"][-1] += f" {line}"
                continue
            if e["degree"]:
                e["degree"] += f" {line}"
                continue
        date = DATE_RANGE_RE.search(line) or SINGLE_DATE_RE.search(line) or _LEADING_DATE_RE.match(line)
        if date:
            line = f"{line[: date.start()]} | {line[date.end():]}"
            line = re.sub(r"\(\s*\|\s*\)?|\|\s*\)", "|", line)
            line = re.sub(rf"\b{_EXPECTED}\|", "|", line, flags=re.IGNORECASE)
        pieces = _pieces(line)
        started = False
        for kind, value in pieces:
            e = current()
            if not kind:
                kind = "school" if not bullet and (not e["school"] or (date and e["dates"])) else "extra"
            if kind == "extra":
                e["extras"].append(value)
                continue
            taken = e[kind] and (kind != "degree" or e["school"] or date)
            if taken and kind == "place":
                e["extras"].append(value)
                continue
            if taken and not started:
                e, started = current(new=True), True
            e[kind] = f"{e[kind]}, {value}" if e[kind] else value
        if date:
            e = current(new=bool(entries and entries[-1]["dates"] and not pieces))
            e["dates"] = e["dates"] or date.group(1).strip()

    out = []
    for i, e in enumerate(entries):
        if not e["school"] and i:  # a second degree under the same school
            e["school"], e["place"] = entries[i - 1]["school"], e["place"] or entries[i - 1]["place"]
        out.append(Education(institution=e["school"], location=e["place"], dates=e["dates"],
                             degree=", ".join([*filter(None, [e["degree"]]), *e["extras"]])))
    return out
