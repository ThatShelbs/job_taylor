"""Whether the candidate's own material backs a skill. One rule for drafting, re-rendering and the
live checks. When it is unsure it says no: a skill left out costs little, a skill that can't be
defended in an interview costs the interview."""

import re

SOFT_SKILL_RE = re.compile(
    r"\b(leadership|leading|stakeholder|executive|communication|strateg\w*|influenc\w*|cross-?functional|"
    r"ownership|mentor\w*|coaching|roadmap\w*|prioriti[sz]ation|collaborat\w*|change management|"
    r"people management|team building|vendor management|product management|product owner\w*|"
    r"decision.making|negotiation|(?:strategic|team|capacity|roadmap|project|program|workforce) planning|governance)\b",
    re.IGNORECASE,
)
_LEADERSHIP_RE = re.compile(
    r"\b(?:led|lead\w*|manag\w*|directors?|head of|stakehold\w*|partner\w*|roadmap\w*|priorit\w*|executives?|"
    r"strateg\w*|mentor\w*|cross-?func\w*|own(?:ed|er|ers|ership|ing|s))\b"
)

# "No experience with Python" is not evidence of Python.
_NEGATED_RE = re.compile(
    r"\b(?:no (?:\w+ )?(?:experience|knowledge|exposure|background|training)|never (?:\w+ )?(?:used|worked|done|touched|had)|"
    r"(?:have|has|had|did|do|does)(?:n't|n’t| not) (?:\w+ )?(?:use|used|work|worked|know|have|had|done|touch|touched)|"
    r"not familiar|unfamiliar|lack\w* (?:of )?experience)\b[^.;\n]*",
    re.IGNORECASE,
)

# Names that are also a letter or an everyday word count only where a language would be written.
_SHORT_NAMES = {"c": "C", "r": "R", "go": "Go"}

_PHRASE_RE = re.compile(r"[\n,;:|•()\[\]/]|\.(?:\s|$)|\s[–—-]\s")
_WINDOW_ENDS = {"with", "using", "by", "for", "at", "from", "through", "as", "in", "on", "via", "and", "that", "while", "into"}
_FILLER = {"the", "a", "an", "of", "our", "all", "its", "their"}
_GENERIC = {"program", "process", "system", "project", "work", "platform"}
_HEADS = {"design", "analysis"}
# Fields and senses a verb does not prove: "learned machine setup" is not Machine Learning.
_NOT_ACTIVITIES = {
    "learning", "accounting", "marketing", "banking", "engineering", "nursing", "consulting", "publishing", "acting", "computing",
    "networking", "contracting",
}
# "Built a churn model" is Churn Modeling; "created Tableau dashboards" is Dashboarding.
_MADE = {"modeling": "model", "modelling": "model", "dashboarding": "dashboard", "forecasting": "forecast", "reporting": "report"}
_MAKING = {"built", "created", "developed", "designed", "launched", "produced", "maintained", "wrote", "delivered"}


def is_soft_skill(skill: str) -> bool:
    return SOFT_SKILL_RE.search(skill) is not None


def _noun(word: str) -> str:
    """One form for a noun: "budgets" -> "budget", "experimentation" -> "experiment"."""
    if word.endswith("ies") and len(word) > 4:
        word = word[:-3] + "y"
    elif word.endswith("s") and not word.endswith(("ss", "is", "us")):
        word = word[:-1]
    shorter = re.sub(r"(?:ation|ing)$", "", word)
    return shorter if len(shorter) >= 6 else word


def _verb_of(head: str, verb: str) -> bool:
    """Is `verb` ("administered") the past tense of the activity `head` ("administration")?"""
    if not verb.endswith("ed") or len(verb) < 6:
        return False
    root = verb[:-2]
    same = next((i for i, (a, b) in enumerate(zip(head, root)) if a != b), min(len(head), len(root)))
    return same >= 4 and same >= len(root) - 2 and (same >= 5 or same == len(root))


def _objects(tokens: list, wanted: list) -> list:
    """The things a verb was done to: "3 systems to the cloud" -> [system], [cloud]. A noun that only
    describes another ("project" in "project engineers") is never a group's last word."""
    groups: list = [[]]
    for t in [*tokens, "to"]:
        if t in _WINDOW_ENDS or (t.endswith(("ing", "ed")) and groups[-1] and _noun(t) not in wanted):
            break
        if t == "to" or t[0].isdigit():
            groups.append([])
        else:
            groups[-1].append(_noun(t))
    for group in groups:
        while group and group[-1] in _GENERIC and group[-1] not in wanted:
            group.pop()
    return groups


def _done_in_other_words(skill: str, evidence: str) -> bool:
    """True when a phrase opens with the skill's own verb and says it was done to the skill's own
    object: "Automated weekly sales reporting" for Reporting Automation. Product names and nouns that
    merely sit near each other never count."""
    words = [w for w in re.findall(r"[a-z0-9+#.]+", skill) if w not in _FILLER | {"and"}]
    if not words or words[-1] in _NOT_ACTIVITIES:
        return False
    head, objects = words[-1], [_noun(w) for w in words[:-1]]
    if head not in _HEADS and not re.search(r"(?:ing|ion|ment)$", head):
        return False
    for phrase in _PHRASE_RE.split(evidence):
        tokens = [t for t in re.findall(r"[a-z0-9+#]+", phrase) if t not in _FILLER]
        for i, verb in enumerate(tokens):
            if i and tokens[i - 1] != "and" and not (i == 1 and tokens[0].endswith("ly")):
                continue
            done, made = _verb_of(head, verb), verb in _MAKING and head in _MADE
            if not done and not made:
                continue
            wanted = objects + ([_MADE[head]] if made and not done else [])
            if not wanted or any(group[-len(wanted):] == wanted for group in _objects(tokens[i + 1 : i + 7], wanted)):
                return True
    return False


def _named(name: str, evidence: str) -> bool:
    """`name` as a whole word or phrase, never inside another name (C in C++, R in R&D)."""
    short = _SHORT_NAMES.get(name.lower())
    if short:
        return re.search(
            rf"(?m)(?:^|[,;/|(:•]\s*|\b(?:in|using|with|and)\s+){short}(?=\s*(?:$|[,;/|).]|and\b|programming|language|code|scripts?)|\s+to\s)",
            evidence,
        ) is not None
    pattern = re.escape(name.lower())
    if " " in name:  # "Experimentation Programs" and "an experimentation program"
        pattern = re.sub(r"(?<=[a-z]{3})(?<!s)s$", "", pattern) + "s?"
    return re.search(rf"(?<![\w]){pattern}(?![\w+#])", evidence.lower()) is not None


def _is_short_form(a: str, b: str) -> bool:
    """CRM and Customer Relationship Management."""
    short, long_ = sorted((a, b), key=len)
    initials = "".join(w[0] for w in re.findall(r"[a-z0-9]+", long_.lower()) if w not in ("and", "of", "the", "for"))
    return re.sub(r"[^a-z0-9]", "", short.lower()).rstrip("s") == initials.rstrip("s")


def _backed(name: str, evidence: str) -> bool:
    general = re.sub(r"\s+(?:modell?ing|analysis|methods?|techniques?)$", "", name, flags=re.IGNORECASE)
    return (
        _named(name, evidence)
        # "Regression Modeling" is the listed skill Regression; "Data Modeling" is not the word data.
        or (general != name and re.search(rf"(?:^|[,;\n])\s*{re.escape(general.lower())}\s*(?:$|[,;\n])", evidence.lower()) is not None)
        or (is_soft_skill(name) and _LEADERSHIP_RE.search(evidence.lower()) is not None)
        or _done_in_other_words(name.lower(), evidence.lower())
    )


# Settled by a background check or a certificate, never by a judgment call.
_DEGREE_OR_YEARS_RE = re.compile(
    r"\b(?:degree|bachelor\w*|master['’]?s|associate['’]?s|b\.?s\.?c?|m\.?s\.?c|mba|ph\.?d|doctorate|juris doctor|j\.d|diploma|ged|"
    r"(?:b\.?a|m\.?a|b\.?s|m\.?s)\.? in|years?|yrs?)\b",
    re.IGNORECASE,
)
_LICENSE_RE = re.compile(
    r"\b(?:certifi\w+|licen[sc]\w*|accredit\w*|clearance|citizen\w*|work authori[sz]ation|visa|notary|bar admission|board eligible|"
    r"pmp|cspo|csm|cpa|cfa|cissp|shrm\w*|s?phr|rn|lpn|lvn|cna|registered nurse|cdl|bls|acls|pals|lcsw|lmft|ccna|ccnp|itil|comptia|"
    r"six sigma|(?:black|green) belt|solutions architect|series \d+)\b",
    re.IGNORECASE,
)
_FIGURE_RE = re.compile(r"[$£€]\s*\d|\d\s*%|\b\d+\s*\+|\b\d+(?:k|m|mm|bn)\b|\bteam of\b", re.IGNORECASE)
_LICENSE_WORDS = {"license", "licensed", "licensure", "licence", "certification", "certified", "certificate", "active", "current", "valid", "state"}


def is_checkable(text: str) -> bool:
    """A degree, license, number of years or figure: an employer checks it, so nobody signs it off."""
    return any(r.search(text) for r in (_DEGREE_OR_YEARS_RE, _LICENSE_RE, _FIGURE_RE))


def states_license(name: str, text: str) -> bool:
    """`text` names this very license or certificate. Degrees and years are never settled this way."""
    if _DEGREE_OR_YEARS_RE.search(name) or _FIGURE_RE.search(name):
        return False
    words = [set(re.findall(r"[a-z0-9+#]+", t.lower())) for t in (name, text)]
    wanted = words[0] - _LICENSE_WORDS - _FILLER - _WINDOW_ENDS
    return bool(wanted) and wanted <= words[1]


# Words that add little to a skill's name: "Long-Term Care" is shown by "24 long-term residents".
# Anything else missing from the proof is the point of the name: "Google Analytics" is not "Google Sheets".
_GENERIC_ROOTS = {
    w[:5] for w in (
        "care", "nursing", "support", "administration", "operations", "coordination", "planning", "education", "training", "service",
        "services", "software", "systems", "processing", "handling", "development", "leadership", "communication", "collaboration",
        "setup", "relations", "maintenance", "oversight",
    )
}


def _roots(text: str) -> set:
    words = re.findall(r"[a-z0-9+#]+", text.lower())
    return {w[:5] for w in words if len(w) > 2 and w not in _FILLER | _WINDOW_ENDS | {"skills", "management", "experience"}}


def about(skill: str, text: str) -> bool:
    """`text` is about this skill, not only about something that shares a word with it."""
    wanted, there = _roots(skill), _roots(text)
    return bool((wanted & there) - _GENERIC_ROOTS) and wanted - there <= _GENERIC_ROOTS


def _could_be_a_twin(skill: str, quote: str, tools: list) -> bool:
    """A product the quote doesn't name: "Google Analytics" for "Google Sheets", or a tool this
    posting lists. A one-word name is treated as a product, since that is what most are."""
    words = re.findall(r"[a-z0-9+#]+", skill.lower())
    listed = any((_roots(skill) & _roots(tool)) - _GENERIC_ROOTS for tool in tools)
    return listed or len(words) < 2 or words[0] in re.findall(r"[a-z0-9+#]+", quote.lower())


def proven_by_quote(proof: dict, material: str, tools: list | tuple = ()) -> list:
    """Skills the draft backed with the candidate's own words. The quote has to be theirs to the
    letter. An ordinary skill may be said in other words ("Trained new assistants" is Staff Training);
    a product or a certificate has to be named."""
    said = " ".join(re.findall(r"[a-z0-9+#]+", _NEGATED_RE.sub(" ", material).lower()))
    return [
        skill for skill, quote in proof.items()
        if " " in (words := " ".join(re.findall(r"[a-z0-9+#]+", quote.lower()))) and f" {words} " in f" {said} "
        and not is_checkable(skill) and (about(skill, quote) or not _could_be_a_twin(skill, quote, tools))
    ]


def supported_form(skill: str, evidence: str) -> str | None:
    """The skill as far as the evidence backs it: unchanged, without the parts in brackets nobody
    mentioned ("Python (PyTorch)" -> "Python"), or None."""
    evidence = _NEGATED_RE.sub(" ", evidence)
    core = re.sub(r"\s*\([^)]*\)", "", skill).strip()
    if core and any(_is_short_form(core, i) and _named(i, evidence) for i in re.findall(r"\(([^)]*)\)", skill)):
        return skill  # "Basic Life Support (BLS)" for a material that says BLS
    if not core or not _backed(core, evidence):
        return None
    for inside in re.findall(r"\(([^)]*)\)", skill):
        if not _is_short_form(core, inside) and not all(_backed(p.strip(), evidence) for p in re.split(r"[,/]", inside) if p.strip()):
            return core
    return skill


def skill_supported(skill: str, evidence: str) -> bool:
    return supported_form(skill, evidence) == skill
