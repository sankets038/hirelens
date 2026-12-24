"""Evidence for work samples, qualifications and internship dates."""
import re
from calendar import month_abbr

from app.services.criteria import degrees
from app.services.resume_text import list_text

MONTHS = {name.lower(): i for i, name in enumerate(month_abbr) if i}
DATES = re.compile(r"\b([a-z]{3,9})\.?\s+(\d{4})\s*(?:[-–—]|to)\s*([a-z]{3,9})\.?\s+(\d{4})\b", re.I)
INTERN = re.compile(r"\bintern(?:ship)?\b", re.I)


def dated_internships(lines: list[str]) -> list[dict]:
    result = []
    for i, line in enumerate(lines):
        match = DATES.search(line)
        if not match or re.search(r"\b\d+[ -]+months?\b", line, re.I):
            continue
        context = [line]
        if not INTERN.search(line):
            if not i or not INTERN.search(lines[i-1]):
                continue
            context.insert(0, lines[i-1])
        if any(re.search(r"\b\d+[ -]+months?\b", quote, re.I) for quote in context):
            continue
        first, last = (MONTHS.get(match[j][:3].lower()) for j in (1, 3))
        if not first or not last:
            continue
        months = (int(match[4]) - int(match[2])) * 12 + last - first + 1
        if 0 < months <= 120:
            result.append({"months": months, "needs_review": True, "evidence": context,
                           "basis": "inclusive_months", "date_range": match[0]})
    return result


def education_evidence(text: str) -> list[dict]:
    rows = {}
    for line in text.splitlines():
        for degree in degrees(line):
            if re.search(r"\b(?:required|seeking applicants|not pursuing|did not complete)\b", line, re.I):
                continue
            quotes = rows.setdefault(degree, [])
            if line.strip() not in quotes and len(quotes) < 3:
                quotes.append(line.strip())
    return [{"degree": name, "evidence": quotes} for name, quotes in rows.items()]


PROJECT_HEADER = re.compile(r"^(?:(?:relevant|personal|college|academic|selected|key|technical) )?projects?[: ]*$", re.I)
STOP_HEADER = re.compile(r"^(?:certifications?|education|skills|languages|(?:work |professional )?experience)\b", re.I)
TECHNIQUES = {
    "AI project": re.compile(r"\b(?:ai|ml|machine learning|deep learning|neural networks?|nlp|"
                             r"natural language processing|sentiment analysis|image classification|"
                             r"llms?|large language models?|text classification|chatbot|computer vision)\b", re.I),
    "Automation project": re.compile(r"\b(?:automat(?:ed|ing|ion)|n8n|zapier|power automate|rpa)\b", re.I),
}
ACTION = re.compile(r"^(?:I )?(?:built|implemented|developed|created|trained|designed|automated|"
                    r"integrated|classified|deployed|cleaned|analyzed|analysed|fine[- ]tuned|evaluated|"
                    r"configured|wrote|processed|used|tested|preprocessed)\b", re.I)
PROJECT_EXCLUSION = re.compile(r"\b(?:course|certificate|certification|tutorial|interested in|"
                               r"learning about|plan to|no experience|did not|want to|another team)\b", re.I)


def project_evidence(text: str) -> list[dict]:
    """Associate a project title with a nearby contribution, never a distant skills list."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    in_projects = False
    findings = {}
    for i, line in enumerate(lines):
        clean = list_text(line).lstrip("# ")
        if PROJECT_HEADER.fullmatch(clean):
            in_projects = True
            continue
        if STOP_HEADER.search(clean):
            in_projects = False
        if PROJECT_EXCLUSION.search(clean):
            continue
        is_action = bool(ACTION.match(clean))
        if not (in_projects or is_action or "|" in clean or re.search(r"\bproject\b", clean, re.I)):
            continue
        for name, pattern in TECHNIQUES.items():
            if not pattern.search(clean):
                continue
            quotes = [line]
            if not is_action and i + 1 < len(lines):
                following = lines[i+1]
                if ACTION.match(list_text(following)) and not PROJECT_EXCLUSION.search(following):
                    quotes.append(following)
            if not is_action and len(quotes) == 1:
                continue
            findings.setdefault(name, {"skill": name, "evidence": quotes})
    return list(findings.values())
