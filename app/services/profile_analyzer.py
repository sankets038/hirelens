from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from app.services.criteria import ambiguous_term, experience_requirement, extract_requirements, is_make_tool
from app.services.qualifications import dated_internships, education_evidence, project_evidence

SKILL_ALIASES: dict[str, tuple[str, ...]] = {
    "Python": ("python", "python programming"),
    "FastAPI": ("fastapi", "fast api"),
    "Django": ("django",),
    "Flask": ("flask",),
    "Product Management": ("product management", "product manager", "product lifecycle"),
    "Analytical Skills": ("analytical skills", "analytical skill"),
    "Stakeholder Management": ("stakeholder management", "stakeholder relationships"),
    "Communication": ("communication", "communications", "communication skills"),
    "Problem-solving": ("problem-solving", "problem solving", "problem‐solving", "problem‑solving",
                        "problem-solving skills", "problem solving skills"),
    "Presentation Skills": ("presentation skills", "presentation"),
    "Technical Requirements": ("technical requirements", "technical requirement"),
    "B2B SaaS": ("b2b saas",),
    "FinTech": ("fintech", "financial technology"),
    "Backend Development": (
        "backend development",
        "back-end development",
        "back end development",
        "backend developer",
        "back-end developer",
        "back end developer",
        "backend engineer",
        "back-end engineer",
        "back end engineer",
        "server-side development",
        "server side development",
    ),
    "Design Portfolio": ("design portfolio",),
    "Portfolio": ("portfolio",),
    "GitHub link": ("github link", "github profile link", "github repository link"),
    "Google Sheets": ("google sheets", "google spreadsheets", "gsheets"),
    "JSON": ("json", "javascript object notation"),
    "n8n": ("n8n",),
    "Make": ("make.com", "make", "integromat"),
    "Zapier": ("zapier",),
    "Power Automate": ("power automate", "microsoft flow"),
    "Workato": ("workato",),
    "Pipedream": ("pipedream",),
    "IFTTT": ("ifttt",),
    "Prompt writing": ("prompt writing", "prompt engineering", "prompt design", "wrote prompts",
                       "designed prompts", "writing prompts", "crafted prompts"),
    "AI API": ("ai api", "ai apis", "llm api", "llm apis", "openai api", "groq api",
               "anthropic api", "gemini api", "claude api"),
    "UI/UX Design": ("ui/ux design", "ui/ux", "user interface design", "user experience design"),
    "Web Applications": (
        "web application",
        "web applications",
        "web app",
        "web apps",
        "web and mobile applications",
    ),
    "Mobile Applications": ("mobile application", "mobile applications", "mobile app", "mobile apps"),
    "User-Centered Design": ("user-centered design", "user centred design", "user-centered design principles"),
    "Typography": ("typography",),
    "Color Theory": ("color theory", "colour theory"),
    "Responsive Design": ("responsive design",),
    "User Interviews": ("user interview", "user interviews"),
    "Design Insight Translation": ("translating insights into actionable design solutions",),
    "Figma": ("figma",),
    "Auto Layout": ("auto-layout", "auto layout"),
    "Design Components": ("design components", "components"),
    "Prototyping": ("prototyping", "prototypes"),
    "HTML": ("html",),
    "CSS": ("css",),
    "Frontend Development": ("frontend development", "front-end development", "front end development"),
    "Motion Design": ("motion design",),
    "Micro-interactions": ("micro-interaction", "micro-interactions"),
    "After Effects": ("after effects",),
    "Principle": ("principle",),
    "Accessibility": ("accessibility", "wcag"),
    "Inclusive Design": ("inclusive design",),
    "Java": ("java",),
    "JavaScript": ("javascript",),
    "Spring Boot": ("spring boot", "springboot"),
    "TypeScript": ("typescript",),
    "C++": ("c++",),
    "C#": ("c#",),
    "SQL": ("sql",),
    "PostgreSQL": ("postgresql", "postgres"),
    "MySQL": ("mysql",),
    "MongoDB": ("mongodb", "mongo db"),
    "Mixpanel": ("mixpanel",),
    "Google Analytics": ("google analytics", "ga4"),
    "Microservices": ("microservices", "microservice"),
    "Apache Kafka": ("apache kafka", "kafka"),
    "API": ("api", "apis"),
    "Redis": ("redis",),
    "React": ("react",),
    "Node.js": ("node.js", "node js"),
    "REST API": ("rest api", "rest apis"),
    "GraphQL": ("graphql",),
    "Git": ("git",),
    "GitHub": ("github",),
    "Linux": ("linux",),
    "Docker": ("docker",),
    "Kubernetes": ("kubernetes",),
    "AWS": ("aws", "amazon web services"),
    "Azure": ("azure",),
    "Google Cloud": ("google cloud", "gcp"),
    "Machine Learning": ("machine learning", "machine-learning", "ml"),
    "Deep Learning": ("deep learning", "deep-learning", "dl"),
    "Large Language Models": ("large language model", "large language models", "llm", "llms"),
    "Credit Risk": ("credit risk", "credit-risk", "domain knowledge in credit risk"),
    "0-to-1 development": ("0-to-1 development", "0-to-1 setting", "operating in a 0-to-1 setting",
                           "zero-to-one development", "zero-to-one setting", "0 to 1 setting"),
    "Autonomous Agents": ("autonomous agent", "autonomous agents", "autonomous AI agents"),
    "Predictive modeling on user behavior": ("predictive modeling on user behavior",
                                             "predictive modelling on user behaviour",
                                             "predictive modeling of user behavior",
                                             "predicting user behavior", "predicted user behavior"),
    "Globally distributed teams": ("globally distributed team", "globally distributed teams",
                                    "globally distributed engineering teams"),
    "LLM orchestration": ("llm orchestration", "orchestrating llms", "orchestrated llms"),
    "Embedding models": ("embedding models", "embedding model"),
    "Vector stores": ("vector stores", "vector store", "vector database", "vector databases"),
    "Transformer models": ("transformer models", "transformer model"),
    "Mentorship": ("mentorship", "mentoring", "mentored"),
    "Design review": ("design review", "design reviews"),
    "Spark": ("apache spark", "spark", "pyspark"),
    "Ray": ("ray",),
    "XGBoost": ("xgboost",),
    "Kubeflow": ("kubeflow",),
    "Gradient Boosting": ("gradient boosting",),
    "Generalized Linear Models": ("generalized linear models", "generalised linear models"),
    "Probabilistic Calibration": ("probabilistic calibration",),
    "MATLAB": ("matlab",),
    "SPSS": ("spss",),
    "Salesforce": ("salesforce",),
    "QuickBooks": ("quickbooks",),
    "Airflow": ("airflow", "apache airflow"),
    "Software Engineering": ("software engineering", "software engineer"),
    "Computer Vision": ("computer vision",),
    "Natural Language Processing": ("natural language processing", "nlp"),
    "Retrieval-Augmented Generation": ("retrieval-augmented generation", "rag"),
    "LangChain": ("langchain",),
    "LangGraph": ("langgraph",),
    "PyTorch": ("pytorch",),
    "TensorFlow": ("tensorflow",),
    "scikit-learn": ("scikit-learn", "sklearn"),
    "pandas": ("pandas",),
    "NumPy": ("numpy",),
    "Excel": ("excel", "microsoft excel", "ms excel"),
    "Power BI": ("power bi",),
    "Tableau": ("tableau",),
    "Agile": ("agile",),
    "Scrum": ("scrum",),
    "CI/CD": ("ci/cd", "continuous integration", "continuous delivery"),
}

PREFERRED_CUES = ("preferred", "nice to have", "bonus", "desirable", "a plus")
PRODUCT_FEATURE_PATTERN = re.compile(
    r"\b(?:implemented|built|developed)\s+(?:an?\s+)?product management\s+"
    r"(?:and order tracking|feature|module|system|tool)\b", re.IGNORECASE
)
EXPERIENCE_PATTERN = re.compile(
    r"(?<!\d)(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:professional\s+)?experience\b",
    re.IGNORECASE,
)
JOB_TITLE_LABEL_PATTERN = re.compile(
    r"^\s*[-•]?\s*(?:\*\*|__)?\s*(?:job\s+title|position|role)\s*[:\-]"
    r"\s*(?:\*\*|__)?\s*(.+?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
LOCATION_LABEL_PATTERN = re.compile(
    r"^\s*[-•]?\s*(?:\*\*|__)?\s*(?:work\s+)?location\s*[:\-]"
    r"\s*(?:\*\*|__)?\s*(.+?)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
NON_TITLE_HEADINGS = {
    "about the job",
    "about the role",
    "job description",
    "full job description",
    "job overview",
    "overview",
    "responsibilities",
    "requirements",
}


def _evidence_snippet(text: str, start: int, end: int, max_length: int = 280) -> str:
    left = max(text.rfind(delimiter, 0, start) for delimiter in ("\n", ".", ";")) + 1
    right_candidates = [position for delimiter in ("\n", ".", ";") if (position := text.find(delimiter, end)) >= 0]
    right = min(right_candidates) if right_candidates else len(text)
    snippet = " ".join(text[left:right].split())
    if len(snippet) <= max_length:
        return snippet

    match_offset = start - left
    snippet_start = max(0, match_offset - max_length // 2)
    snippet_end = min(len(snippet), snippet_start + max_length)
    if snippet_end - snippet_start < max_length:
        snippet_start = max(0, snippet_end - max_length)
    return snippet[snippet_start:snippet_end].strip()


def extract_job_metadata(text: str) -> tuple[str | None, str | None]:
    """Infer draft title and location from common job-posting headings."""
    title_match = JOB_TITLE_LABEL_PATTERN.search(text)
    title = title_match.group(1).strip() if title_match else None
    if not title:
        for line in text.splitlines():
            candidate = re.sub(r"^[\s#>*•-]+", "", line).strip().strip("*_`")
            if (
                candidate
                and len(candidate) <= 120
                and len(candidate.split()) <= 12
                and candidate.casefold().rstrip(":") not in NON_TITLE_HEADINGS
                and not candidate.casefold().startswith(("location:", "company:", "department:"))
                and not re.search(r"[.!?]", candidate)
                and not candidate.casefold().startswith(
                    ("we are looking", "we're looking", "we are seeking", "join our team", "the ideal candidate")
                )
            ):
                title = candidate.rstrip(":")
                break

    location_match = LOCATION_LABEL_PATTERN.search(text)
    location = location_match.group(1).strip() if location_match else None
    if location:
        location = location[:200]
    return title[:200] if title else None, location


SKILL_CREDIT = {"demonstrated": 100, "practical": 75, "listed": 50}
WORK_ACTION = re.compile(
    r"^(?:I\s+)?(?:built|developed|wrote|designed|implemented|automated|created|maintained|"
    r"deployed|integrated|debugged|optimized|analysed|analyzed|delivered|tested|managed|"
    r"configured|migrated|reconciled|published|led|used|communicated|trained|classified|preprocessed|"
    r"cleaned|crafted|diagnosed|identified|isolated|investigated|resolved|traced|called|consumed|"
    r"evaluated|mentored|orchestrated|predicted|applied(?!\s+(?:for|to)\b))\b", re.I
)

# Keep this narrow. Systems that communicate with one another are not evidence
# of a candidate explaining their work to people.
COMMUNICATING_RESULTS = re.compile(
    r"\bcommunicat(?:e|ed|ing)\s+(?:(?:the|my|our|key|technical|analytical)\s+){0,2}"
    r"(?:findings|results|insights|recommendations|progress|updates)\b", re.I
)
CONCEPT_EVIDENCE = {
    "Communication": COMMUNICATING_RESULTS,
    "Problem-solving": re.compile(
        r"\b(?:diagnosed|identified|isolated|investigated|resolved|traced) (?:the )?(?:root cause|"
        r"data discrepancy|data discrepancies|production incident|query bottleneck)\b", re.I),
    "Prompt writing": re.compile(r"\b(?:wrote|designed|created|refined|tested) (?:\w+ ){0,2}prompts?\b", re.I),
    "API": re.compile(r"\b(?:built|called|consumed|implemented|integrated) (?:an? )?(?:REST(?:ful)?|HTTP) endpoints?\b", re.I),
}
NEGATED_SKILL = re.compile(
    r"\b(?:did not|does not|do not|never|unable to|no experience (?:in|with))\s*$", re.I
)


def evidence_level(quote: str) -> str:
    line = re.sub(r"^[^\w]+", "", quote.strip())
    if WORK_ACTION.search(line) and len(line.split()) >= 4:
        return "demonstrated"
    if re.search(r"\b(?:hands[- ]on|practical experience|worked with|used)\b", line, re.I):
        return "practical"
    return "listed"


def extract_skill_evidence(text: str, *, prioritize_work: bool = False) -> list[dict[str, Any]]:
    """Find known skill mentions and return short source snippets for review."""
    findings: list[dict[str, Any]] = []
    for canonical, aliases in SKILL_ALIASES.items():
        evidence: list[str] = []
        patterns = [re.compile(rf"(?<!\w){re.escape(alias)}(?!\w)", re.I) for alias in aliases]
        if prioritize_work and canonical in CONCEPT_EVIDENCE:
            patterns.append(CONCEPT_EVIDENCE[canonical])
        if canonical == "GitHub link":
            patterns.append(re.compile(r"\bgithub\.com/[\w.-]+(?:/[\w.-]+)?", re.I))
        for pattern in patterns:
            for match in pattern.finditer(text):
                if ambiguous_term(canonical, match):
                    continue
                snippet = _evidence_snippet(text, match.start(), match.end())
                if canonical == "Make" and match[0].casefold() == "make" and not is_make_tool(snippet):
                    continue
                if canonical == "GitHub link" and not re.search(r"github\.com/[\w-]", match[0], re.I):
                    continue
                if canonical == "Portfolio" and re.search(r"\b(?:investment|stock|financial|loan) portfolio\b", snippet, re.I):
                    continue
                if NEGATED_SKILL.search(
                    text, max(0, match.start() - 32), match.start()
                ):
                    continue
                if canonical == "Product Management" and PRODUCT_FEATURE_PATTERN.search(snippet):
                    continue
                if snippet and snippet not in evidence:
                    evidence.append(snippet)
        if evidence:
            if prioritize_work:
                evidence.sort(key=lambda quote: SKILL_CREDIT[evidence_level(quote)], reverse=True)
            findings.append({"skill": canonical, "evidence": evidence[:3]})
    return findings


def _merge_case_insensitive(existing: Iterable[str], additions: Iterable[str]) -> list[str]:
    merged = list(existing)
    seen = {value.casefold() for value in merged}
    for value in additions:
        if value.casefold() not in seen:
            merged.append(value)
            seen.add(value.casefold())
    return merged


def analyze_job_description(description: str, model_items=(), *, proposed_years=None, quote="") -> dict[str, Any]:
    title, location = extract_job_metadata(description)
    criteria = extract_requirements(description, SKILL_ALIASES, model_items)
    experience_years, experience_evidence = experience_requirement(description, proposed_years, quote)
    return {
        "title": title,
        "location": location,
        **criteria,
        "min_experience_years": experience_years,
        "experience_evidence": experience_evidence,
        "analyzer": "keyword_baseline",
    }


EXCLUDED_CLAUSE = re.compile(
    r"\b(?:(?:the|another|a separate|their|our|a)\s+(?:[\w-]+\s+){0,3}team\s+(?:that\s+)?"
    r"(?:operated|managed|ran|maintained|owned|deployed|used|built|communicated|applied|evaluated|"
    r"mentored|orchestrated|predicted)|"
    r"(?:the )?(?:role|job|position|employer) (?:needs|requires|mentions)|"
    r"(?:plan(?:ning)?|hope|want|intend|aim) to (?:use|learn|study|try|explore|apply|evaluate)|"
    r"applied (?:for|to)\b|"
    r"(?:interested in|looking to) (?:learn(?:ing)?|explore|use)|"
    r"(?:have |has )?never(?: used| worked with)?|(?:did|do|does|have|has|was|were) not|"
    r"(?:didn|don|doesn|haven|hasn|wasn|weren)['’]t|without|no(?![- ](?:code|sql))|"
    r"not(?! only\b)|rather than|instead of)\b",
    re.I,
)
DENIED_SUFFIX = re.compile(
    r"\b(?:was|were|is|are|has been|have been)\s+(?:not|never)\s+"
    r"(?:used|needed|implemented|learned|deployed|required|applied|evaluated)\b", re.I
)


def candidate_contribution_text(resume_text: str) -> str:
    """Use the same supported clauses for the model, catalog, and citation checks."""
    parts = re.split(r"(?<=[.!?;])\s+|\n|,\s+(?=(?:while |and |but )?I\b)|\s+but\s+",
                     resume_text, flags=re.I)
    kept = []
    for clause in parts:
        if DENIED_SUFFIX.search(clause):
            continue
        excluded = EXCLUDED_CLAUSE.search(clause)
        if excluded:
            clause = clause[:excluded.start()]
        if clause.strip():
            kept.append(clause.strip())
    return "\n".join(kept)


def internship_durations(text: str) -> list[dict[str, Any]]:
    """Keep explicit durations separate, including date rows split by PDF extraction."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    roles = [line for line in lines if re.search(r"\bintern\s*\|", line, re.I)
             and line.count("|") == 1]
    dated_roles = [line for line in lines if re.search(r"\b\d{4}\s*[-–—]\s*\w+\s+\d{4}\b", line)]
    durations = dated_internships(lines)
    for index, line in enumerate(lines):
        match = re.search(r"\b(\d{1,3})[ -]+months?\b", line, re.I)
        if not match or not int(match[1]):
            continue
        context = [line]
        inferred = False
        if not re.search(r"\bintern(?:ship)?\b", line, re.I):
            previous = lines[index - 1] if index else ""
            if not re.search(r"\bintern(?:ship)?\b", previous, re.I):
                if len(roles) != 1 or dated_roles != [line]:
                    continue
                previous = roles[0]
                inferred = True
            if not re.search(r"\b\d{4}\b|^\d+[ -]+months?\b", line, re.I):
                continue
            context.insert(0, previous)
        durations.append({"months": int(match[1]), "evidence": context, "needs_review": inferred})
    return durations


def analyze_candidate_resume(resume_text: str) -> dict[str, Any]:
    contribution = candidate_contribution_text(resume_text)
    findings = extract_skill_evidence(contribution, prioritize_work=True)
    projects = project_evidence(contribution)
    findings.extend(projects)
    experience_matches = list(EXPERIENCE_PATTERN.finditer(contribution))
    experience_years = (
        max(float(match.group(1)) for match in experience_matches) if experience_matches else None
    )
    experience_evidence = [
        _evidence_snippet(contribution, match.start(), match.end())
        for match in experience_matches[:3]
    ]
    summary = " ".join(experience_evidence)[:1000] or None
    return {
        "skills": [finding["skill"] for finding in findings],
        "skill_evidence": findings,
        "experience_years": experience_years,
        "experience_summary": summary,
        "internships": internship_durations(resume_text),
        "education": education_evidence(contribution),
        "projects": projects,
        "experience_evidence": experience_evidence,
        "analyzer": "keyword_baseline",
    }


def merge_skills(existing: list[str], additions: list[str]) -> list[str]:
    return _merge_case_insensitive(existing, additions)
