"""Reading the experience section of someone's own resume, whatever order it puts things in.

Every job is anchored on its dates. The short lines around them are read for what they are
(a job title, an employer, a place) rather than by position, so "Company / Title", "Title /
Company", "Title at Company", and several titles stacked under one employer all come out the
same. What can't be told apart is left blank for the review screen, never guessed."""

import re
from dataclasses import dataclass, field

from .models import Job

MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
SEASON = r"(?:spring|summer|fall|autumn|winter)"
YEAR = r"(?:(?:19|20)\d{2}|['’]\d{2})"
DATE_POINT = rf"(?:(?:{MONTH}|{SEASON}),?\s+)?(?:\d{{1,2}}/)?{YEAR}"
DATE_RANGE_RE = re.compile(
    rf"({DATE_POINT}\s*(?:(?:-|–|—|to|through|until)\s*(?:{DATE_POINT}|present|current|now|today|ongoing|date))(?!\w))",
    re.IGNORECASE,
)
SINGLE_DATE_RE = re.compile(rf"({DATE_POINT})\s*\)?\s*$", re.IGNORECASE)

_TITLE_WORDS = """accountant actuary adjuster administrator advisor adviser agent aide ambassador analyst apprentice
architect assistant associate attendant attorney auditor baker barista bartender bookkeeper broker buyer captain
caregiver carpenter cashier ceo cfo cto coo cmo chef chief clerk clinician coach consultant contractor controller cook
coordinator counsel counselor curator custodian designer developer director dispatcher doctor driver economist
editor educator electrician engineer estimator evangelist examiner executive facilitator fellow foreman founder
freelancer generalist geologist guard head hostess hygienist inspector instructor intern investigator janitor
journalist lawyer lead leader lecturer librarian lieutenant machinist manager marketer mechanic merchandiser
nanny nurse officer operator optician owner paralegal paramedic partner pharmacist photographer physician physicist
pilot planner plumber president principal processor producer professor programmer promoter psychologist
realtor receptionist recruiter registrar reporter representative researcher resident salesperson scientist
secretary sergeant server specialist statistician stocker strategist stylist superintendent supervisor surgeon
surveyor svp teacher teller therapist trainer translator treasurer tutor underwriter veterinarian vp waiter waitress
warden welder writer rep mgr dir""".split()
_TITLE = rf"(?:{'|'.join(_TITLE_WORDS)})"
_LEVEL = r"(?:\s+(?:[ivx]{1,4}|\d|jr\.?|sr\.?))?"
# A title word that opens or closes one comma/"of"/"for" segment: "Senior Analyst II", "Director, Growth", "Head of Data".
_TITLE_RE = re.compile(
    rf"(?:^|[,/&]\s*|\b(?:and|of|for|to)\s+)(?:(?:senior|sr\.?|junior|jr\.?|vice|assistant|associate|deputy|interim|global|"
    rf"regional|national|executive|managing|general|chief|lead|staff|principal|group|co-?)[\s-]+)*{_TITLE}\b"
    rf"|\b{_TITLE}{_LEVEL}\s*(?:$|[,/&(:]|\s(?:and|of|for|to)\b)",
    re.IGNORECASE,
)
_COMPANY_RE = re.compile(
    r"\b(inc|llc|llp|ltd|limited|plc|gmbh|pty|corp|corporation|co|company|companies|group|holdings|partners|technologies|university|college|"
    r"hospital|clinic|school|schools|bank|associates|foundation|institute|agency|industries|laboratories|labs|systems|solutions|services)\.?\)?$",
    re.IGNORECASE,
)
_STATES = """alabama alaska arizona arkansas california colorado connecticut delaware florida georgia hawaii idaho
illinois indiana iowa kansas kentucky louisiana maine maryland massachusetts michigan minnesota mississippi missouri
montana nebraska nevada ohio oklahoma oregon pennsylvania tennessee texas utah vermont virginia washington wisconsin
wyoming ontario quebec alberta canada england scotland wales ireland france germany spain italy portugal netherlands
belgium switzerland austria sweden norway denmark finland poland india china japan singapore australia mexico brazil
israel uk usa""".split() + [
    "new hampshire", "new jersey", "new mexico", "new york", "north carolina", "north dakota", "rhode island",
    "south carolina", "south dakota", "west virginia", "district of columbia", "british columbia", "nova scotia",
    "united kingdom", "united states", "new zealand", "hong kong", "south korea", "south africa", "costa rica",
]
_REGION = rf"(?:[A-Z]{{2}}|D\.C\.|(?i:{'|'.join(_STATES)}))"
_CITY = r"[A-Z][\w.'’-]*(?:[ -][A-Z][\w.'’-]*){0,3}"
_PLACE = rf"{_CITY},\s*{_REGION}(?:\s+\d{{5}})?(?:,\s*(?:USA?|U\.S\.A?\.|Canada))?"
_REMOTE = r"(?i:remote|hybrid|on-?site)"
_PLACE_RE = re.compile(rf"^\(?(?:{_PLACE}(?:\s*[(/-]?\s*{_REMOTE}\)?)?|{_REMOTE}(?:\s*[,(/-]\s*.+)?)\)?$")
_TRAILING_PLACE_RE = re.compile(rf"^(.+?)(?:,|\s\(|\s-|\s{{2,}})\s*({_PLACE}|{_REMOTE})\)?$")
_SEPARATORS_RE = re.compile(r"\s*[|·•]\s*|\t+|\s+[–—-]\s+|\s{3,}")
_AT_RE = re.compile(r"\s+(?:at|@)\s+(?=[A-Z0-9])")
_OPEN_END_RE = re.compile(r"(?:[,;:&/(-]|\b(?:and|or|the|a|an|of|to|for|with|in|on|by|from|using|across|including))$", re.IGNORECASE)
_EDGES = " \t|,;:-–—()·•"
MAX_HEADER_WORDS = 12


@dataclass
class _Line:
    text: str
    bullet: bool
    raw_length: int
    blank_before: bool = False


@dataclass
class _Entry:
    dates: str
    title: str = ""
    company: str = ""
    location: str = ""
    unknown: list = field(default_factory=list)  # short text that is neither clearly a title nor a place
    bullets: list = field(default_factory=list)
    packed: bool = False  # title and employer shared one comma-separated piece


def is_title(text: str) -> bool:
    return bool(_TITLE_RE.search(text)) and not _COMPANY_RE.search(text)


def is_place(text: str) -> bool:
    return bool(_PLACE_RE.match(text))


def _header_like(text: str) -> bool:
    """Short, starts like a name, and doesn't read as a sentence."""
    if not text or text[0].islower() or len(text.split()) > MAX_HEADER_WORDS:
        return False
    return not text.endswith((".", ";")) and (not text.endswith("!") or len(text.split()) <= 6) or bool(_COMPANY_RE.search(text) or re.search(r"\b(?:[A-Z]\.)+$|\b[JS]r\.$", text))


def _date_in(text: str, single_ok: bool):
    """The date range of a header line: at its start or end, with little else around it."""
    match = DATE_RANGE_RE.search(text)
    if match and len((text[: match.start()] + text[match.end():]).split()) <= MAX_HEADER_WORDS:
        before, after = text[: match.start()].strip(_EDGES), text[match.end():].strip(_EDGES)
        if not after or not before or _SEPARATORS_RE.search(text) or is_place(after):
            return match
        return None
    if single_ok:
        match = SINGLE_DATE_RE.search(text)
        rest = text[: match.start()].strip(_EDGES) if match else ""
        if rest and len(rest.split()) <= 8 and _header_like(rest) and is_title(rest):
            return match
    return None


def _read_header(text: str, entry: _Entry) -> None:
    """Sort one header line's pieces into the entry's title, place, and still-unknown text."""
    for piece in _SEPARATORS_RE.split(text):
        piece = piece.strip(_EDGES) if not is_place(piece.strip()) else piece.strip(" \t|,;:()")
        if not piece:
            continue
        if is_place(piece):
            entry.location = entry.location or piece
            continue
        trailing = _TRAILING_PLACE_RE.match(piece)
        if trailing:
            entry.location = entry.location or trailing.group(2).strip()
            piece = trailing.group(1).strip(_EDGES)
        at = _AT_RE.search(piece)
        if at and is_title(piece[: at.start()]):
            entry.title = entry.title or piece[: at.start()].strip(_EDGES)
            entry.company = entry.company or piece[at.end():].strip(_EDGES)
        elif _COMPANY_RE.search(piece) and not entry.title and not entry.company and (split := _split_title_company(piece)):
            entry.title, entry.company = split
            entry.packed = True
        elif is_title(piece) and not entry.title:
            entry.title = piece
        else:
            entry.unknown.append(piece)


def _split_title_company(text: str) -> tuple | None:
    """("Analyst", "Contoso Retail") from "Analyst, Contoso Retail" in either order."""
    for comma in reversed([m.start() for m in re.finditer(",", text)]):
        left, right = text[:comma].strip(), text[comma + 1:].strip()
        if is_title(left) and not is_title(right):
            return left, right
        if is_title(right) and not is_title(left):
            return right, left
    return None


def parse_experience(lines: list, is_bullet, strip_bullet, wrapped: bool = True) -> tuple:
    """(jobs, unread lines) from the section's raw lines. `wrapped` is False for Word files, where a paragraph is
    one line, so nothing is a continuation of the line above it."""
    items, blank = [], False
    for raw in lines:
        text = raw.strip()
        if not text:
            blank = True
            continue
        bullet = is_bullet(raw)
        items.append(_Line(strip_bullet(raw) if bullet else text, bullet, len(raw.strip()), blank))
        blank = False
    marked = any(i.bullet for i in items)
    longest = max((i.raw_length for i in items), default=0)
    dates = {n: m for n, i in enumerate(items) if not i.bullet and (m := _date_in(i.text, single_ok=marked))}

    def continues(n: int) -> bool:
        """Line n carries on the sentence above it instead of starting something new."""
        text, above = items[n].text, items[n - 1]
        if not wrapped or n == 0 or (n - 1) in dates:
            return False
        if text[0].islower() or _OPEN_END_RE.search(above.text):
            return True
        if items[n].blank_before or above.text.endswith((".", "!", "?")):
            return False
        if _TRAILING_PLACE_RE.match(text) or _COMPANY_RE.search(text) or text.isupper() or is_title(text):
            return False
        return above.raw_length >= 0.8 * longest and longest >= 60

    header: dict = {}  # line number -> the dated line it belongs to
    order = sorted(dates)
    for pos, d in enumerate(order):
        header[d] = d
        before = order[pos - 1] if pos else -1
        own = _Entry("")
        match = dates[d]
        _read_header(items[d].text[: match.start()] + "\t" + items[d].text[match.end():], own)
        named = bool(own.title or own.company) + bool(own.company or own.unknown)
        n = d - 1
        # Lines above: an employer over its title, or both over a line of dates.
        while named < 2 and n > before and n not in header and not items[n].bullet and _header_like(items[n].text):
            if continues(n) and (items[n - 1].bullet or n - 1 not in header):
                break
            if not marked and n - 1 > before and not items[n].blank_before and named and not _names_employer(items[n].text):
                break  # no bullet marks to go by: only take a line that is plainly an employer
            header[n] = d
            named += not is_place(items[n].text)
            if items[n].blank_before and named:
                break
            n -= 1
        # Lines below, before the first bullet: the title under an employer, or the reverse.
        n, stop = d + 1, order[pos + 1] if pos + 1 < len(order) else len(items)
        while named < 2 and n < stop and not items[n].bullet and _header_like(items[n].text):
            if n + 1 == stop and stop in dates and _undated_employer_above(items, dates, stop, own):
                break  # this line heads the next job
            header[n] = d
            named += not is_place(items[n].text)
            n += 1
        if named >= 2 and n < stop and not items[n].bullet and is_place(items[n].text):
            header[n] = d

    entries, unread = [], []
    for n, item in enumerate(items):
        if n in dates:
            entry = _Entry(dates[n].group(1).strip())
            for k in sorted(k for k, owner in header.items() if owner == n):
                text = items[k].text
                if k == n:
                    text = text[: dates[n].start()] + "\t" + text[dates[n].end():]
                _read_header(text, entry)
            entries.append(entry)
        elif n in header:
            continue
        elif not entries:
            unread.append(item.text)  # before any dated job: report it, never drop it silently
        elif not item.bullet and entries[-1].bullets and (continues(n) or (marked and wrapped and not _header_like(item.text))):
            prev = entries[-1].bullets[-1]
            entries[-1].bullets[-1] = prev[:-1] + item.text if prev.endswith("-") and item.text[0].islower() else f"{prev} {item.text}"
        else:
            entries[-1].bullets.append(item.text)
    return _resolve(entries), unread


def _names_employer(text: str) -> bool:
    return bool(_TRAILING_PLACE_RE.match(text) or _COMPANY_RE.search(text) or text.isupper())


def _undated_employer_above(items: list, dates: dict, d: int, own: _Entry) -> bool:
    """The next dated line names only a title, so the line above it is its employer."""
    nxt = _Entry("")
    _read_header(items[d].text[: dates[d].start()] + "\t" + items[d].text[dates[d].end():], nxt)
    return bool(nxt.title) and not nxt.unknown and not nxt.company and bool(own.title)


def _resolve(entries: list) -> list:
    """Name each entry's employer and title, carrying an employer down to titles stacked beneath it."""
    jobs, parent, one_line = [], None, None
    for n, e in enumerate(entries):
        if e.unknown and not e.company:
            e.company = e.unknown.pop(0)
        if e.unknown and not e.title:
            e.title = e.unknown.pop(0)  # an unusual title next to a known employer
        if e.unknown and not e.location:
            e.location = e.unknown.pop(0)
        if e.title and not e.company and (parent is None or one_line):
            split = _split_title_company(e.title)
            if split:
                e.title, e.company = split
                e.packed = True
        if e.packed:
            one_line = True
        elif one_line is None and e.company:
            one_line = False
        if e.company and not e.title and not e.bullets and n + 1 < len(entries) and entries[n + 1].title and not (
            entries[n + 1].company or entries[n + 1].unknown
        ):
            parent = e  # the employer's own line over the titles held there
            continue
        if e.title and not e.company and parent:
            e.company, e.location = parent.company, e.location or parent.location
        elif e.company:
            parent = e
        jobs.append(Job(company=e.company, location=e.location, dates=e.dates, title=e.title,
                        bullets=[" ".join(b.split()) for b in e.bullets]))
    return jobs
