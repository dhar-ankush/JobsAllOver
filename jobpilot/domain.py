"""Validation and local, explainable application preparation."""
import re
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from typing import Literal
from .portals import GH_HOSTS, LEVER_HOSTS, destination
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

STATES = ("Inbox", "Shortlisted", "Ready", "Applied", "Interview", "Offer", "Closed")
TRACKING = {"refid", "trackingid", "trk", "trkemail", "gh_src", "lipi", "midtoken", "lever-source"}


def canonical(url):
    raw = url.strip()
    if not raw or re.search(r'[\s\\\x00-\x1f\x7f]', raw):
        raise ValueError("Use an HTTPS job link without spaces.")
    parsed = urlsplit(raw)
    host = parsed.hostname or ""
    if (parsed.scheme != "https" or parsed.netloc.lower() != host or
            not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,}", host) or ".." in host):
        raise ValueError("Use a public HTTPS job link without credentials or a port.")
    path = parsed.path.rstrip("/")
    if host == "linkedin.com" or host.endswith(".linkedin.com"):
        match = re.fullmatch(r"/(?:comm/)?jobs/view/(?:[^/]*-)?(\d+)", path)
        number = match[1] if match else dict(parse_qsl(parsed.query)).get("currentJobId", "")
        if not re.fullmatch(r"\d+", number):
            raise ValueError("Paste the individual LinkedIn job link with its job ID.")
        return "https://www.linkedin.com/jobs/view/" + number
    if host == "jobs.ashbyhq.com":
        path = path.removesuffix("/application").removesuffix("/apply")
    if host in LEVER_HOSTS or host=="apply.workable.com":
        path = path.removesuffix("/apply")
    query = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True)
             if k.lower() not in TRACKING and not k.lower().startswith("utm_")]
    if host in LEVER_HOSTS | GH_HOSTS | {"jobs.ashbyhq.com","jobs.smartrecruiters.com","apply.workable.com"}:
        query = []
    return urlunsplit(("https", host, path, urlencode(query), ""))


def channel(url):
    host = urlsplit(url).hostname
    if host == "www.linkedin.com":
        return "LinkedIn"
    if host in GH_HOSTS:
        return "Greenhouse"
    if host in LEVER_HOSTS:
        return "Lever"
    if host == "jobs.ashbyhq.com":
        return "Ashby"
    if host=="apply.workable.com":
        return "Workable"
    if host in ("jobs.smartrecruiters.com","www.smartrecruiters.com"):
        return "SmartRecruiters"
    return "Company site"


def assist_url(url):
    return destination(canonical(url))


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, str_max_length=40000)


class Job(Model):
    url: str = Field(max_length=2500)
    company: str = Field(min_length=1, max_length=140)
    title: str = Field(min_length=1, max_length=180)
    location: str = Field(default="", max_length=210)
    description: str = ""
    questions: str = Field(default="", max_length=4000)

    published: str = Field(default="", max_length=60)

    @field_validator("published")
    @classmethod
    def date(cls, value):
        if not value:
            return ""
        from datetime import datetime, timezone
        dt = datetime.fromisoformat(value)
        if not dt.tzinfo:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat(timespec="seconds")

    _url = field_validator("url")(canonical)


class Profile(Model):
    name: str = Field(default="", max_length=100)
    headline: str = Field(default="", max_length=200)
    email: str = Field(default="", max_length=160)
    phone: str = Field(default="", max_length=60)
    linkedin: str = Field(default="", max_length=200)
    location: str = Field(default="", max_length=120)
    target: str = Field(default="Germany", min_length=1, max_length=100)
    relocate: bool = True
    sponsor: bool = True
    authorised: Literal["Yes", "No", "Unconfirmed"] = "Unconfirmed"
    years: str = Field(default="", max_length=25)
    notice: str = Field(default="", max_length=100)
    salary: str = Field(default="", max_length=100)
    skills: list[str] = Field(default_factory=list, max_length=100)
    summary: str = Field(default="", max_length=1600)
    experience: str = Field(default="", max_length=16000)
    education: str = Field(default="", max_length=2000)
    summaries: dict[Literal["backend","lead","kafka","cloud","ai"],str]=Field(default_factory=dict)

    @field_validator("summaries")
    @classmethod
    def validate_summaries(cls, summaries):
        if any(len(v)>1200 for v in summaries.values()):
            raise ValueError("A focused summary must fit in 1,200 characters.")
        return {k:v for k,v in summaries.items() if v}

    verified: bool = False
    german: Literal["Unconfirmed","None","A1","A2","B1","B2","C1","C2"]="Unconfirmed"
    english: Literal["Unconfirmed","None","A1","A2","B1","B2","C1","C2"]="Unconfirmed"
    minimum_eur: int | None = Field(default=None,ge=1,le=10000000)

    @field_validator("skills")
    @classmethod
    def unique(cls, values):
        if any(len(v) > 60 for v in values):
            raise ValueError("Each skill must fit in 60 characters.")
        return list(dict.fromkeys(v for v in values if v))

    @model_validator(mode="after")
    def review(self):
        if self.email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", self.email):
            raise ValueError("Check your email address.")
        if self.verified and not all([self.name, self.email, self.headline, self.summary, self.experience, self.skills]):
            raise ValueError("Before confirming, fill in name, headline, email, summary, experience and skills.")
        return self


class Feed(Model):
    kind: Literal["Greenhouse", "Lever", "Lever EU", "Ashby", "SmartRecruiters"]
    company: str = Field(min_length=1, max_length=100)
    token: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")


class Settings(Model):
    feeds: list[Feed] = Field(default_factory=list, max_length=15)
    titles: str = Field(default="backend,back-end,java,kafka,software engineer,architect,platform engineer,entwickler,software developer,agentic,ai engineer,ai platform,genai,llm,developer tools,confluent,streaming,distributed systems,ki-entwickler", max_length=400)
    locations: str = Field(default="Germany,Deutschland,Berlin,Munich,München,Hamburg,Frankfurt,Düsseldorf,Cologne,Köln,Stuttgart,Leipzig,Germany Remote", max_length=600)
    gmail: bool = False
    age_hours: Literal[0,24,48,72,168] = 48
    daily_limit: int = Field(default=10,ge=1,le=10)
    minimum_score: int = Field(default=80,ge=50,le=100)
    first_seen: bool = True
    gh_questions: bool = True
    reply_sync: bool = False
    reminders: bool = True
    follow_days: int = Field(default=7,ge=1,le=60)
    inbox: bool = True
    download_csv: bool = False
    export_brief: bool = True
    use_preferences: bool = True


ALIASES = {
    "Java": r"java(?:\s?(?:8|11|17|21|25))?", "Spring Boot": r"spring[- ]?boot",
    "REST APIs": r"rest(?:ful)?(?:[- ]apis?)?", "Kafka": r"(?:apache )?kafka",
    "Microservices": r"micro[- ]?services?", "Kubernetes": r"kubernetes|k8s|aks",
    "Azure": r"azure|aks", "PostgreSQL": r"postgres(?:ql)?", "AWS": r"aws|amazon web services",
    "OAuth": r"oauth(?: ?2(?:\.0)?)?", "JUnit": r"junit(?: ?5)?", "Node.js": r"node\.?js",
    "Go": r"golang|go programming", "React": r"react(?:\.?js)?",
    "CI/CD": r"ci/cd|continuous integration", "Generative AI": r"generative ai|genai",
}
CATALOGUE = list(ALIASES) + [
    "Docker", "TypeScript", "Python", "JavaScript", "Kotlin", "Scala", "Rust", "C#", "C++",
    "GCP", "Terraform", "Redis", "Elasticsearch", "GraphQL", "MongoDB", "MySQL", "Angular",
    "Spark", "Flink", "gRPC", "Jenkins", "OpenAPI", "GitHub Copilot", "RabbitMQ", "Databricks",
]
ROLE = r"\b(?:back[- ]?end|java|kafka|software (?:developer|engineer)|architect|platform engineer|softwareentwickler|entwickler|softwarearchitekt|backendentwickler|technische[r]? leiter|agentic|ai engineer|genai|ai platform|llm engineer|ki-entwickler|confluent|streaming|developer tools|distributed systems)\b"
GERMANY = r"\b(?:germany|deutschland|berlin|munich|münchen|hamburg|frankfurt|düsseldorf|cologne|köln|stuttgart|leipzig|bonn|dresden|essen|nuremberg|nürnberg|dortmund|heidelberg|karlsruhe|bremen|hannover|bavaria|bayern|potsdam|würzburg|mannheim|augsburg)\b"


def contains(text, skill):
    pattern = ALIASES.get(skill, re.escape(skill))
    return bool(re.search(r"(?<!\w)(?:" + pattern + r")(?!\w)", text, re.I))


def sponsorship(description):
    from .matching import visa_check
    return visa_check(description)[:2]


def analyse(job, p):
    from .matching import evaluate
    return evaluate(job, p)


def ordered_experience(p, matched):
    sections = []
    for block in re.split(r"\n\s*\n", p.experience.strip()):
        if not block:
            continue
        header, *rows = block.strip().splitlines()
        rows = [r.strip().lstrip("-• ").strip() for r in rows if r.strip()]
        rows.sort(key=lambda s: -sum(contains(s, kw) for kw in matched))
        sections.append((header, rows))
    return sections


def draft(job, p, info):
    matched = info["matched"]
    points = [row for _, rows in ordered_experience(p, matched) for row in rows]
    points.sort(key=lambda s: -sum(contains(s, kw) for kw in matched))
    if "variant" in info:
        relevant = [h["text"] for h in info["variant"]["highlights"]]
        points=list(dict.fromkeys([*relevant,*points]))
        matched=sorted(matched,key=info["variant"]["skills"].index)
    paragraphs = ["Dear Hiring Team,", f"I am applying for the {job.title} position at {job.company}. " + p.summary]
    if points:
        selected = []
        for row in points[:2]:
            if re.match(r"^(Built|Developed|Led|Designed|Created|Managed|Implemented|Architected|Integrated|Delivered|Deployed|Moved|Migrated|Organised|Optimised|Improved|Maintained|Launched|Introduced|Reduced|Increased|Mentored|Established|Owned)\b", row):
                row = "I " + row[0].lower() + row[1:]
            if not row.endswith((".", "?", "!")):
                row += "."
            selected.append(row)
        paragraphs.append(" ".join(selected))
    if matched:
        paragraphs.append("I would welcome a conversation about how my experience with " + join_words(matched[:3]) + " could help your team.")
    if p.relocate:
        paragraphs.append(f"I am open to relocating to {p.target}." + (" I would need employer support for my work visa." if p.sponsor else ""))
    paragraphs.extend(["Thank you for considering my application.", "Kind regards,\n" + p.name])
    return "\n\n".join(paragraphs)


def join_words(items):
    return ", ".join(items[:-1]) + " and " + items[-1] if len(items) > 1 else items[0]


def answers(job, p):
    def yn(b):
        return "Yes" if b else "No"
    fields = {"Full name":p.name, "Email":p.email, "Phone":p.phone, "Current location":p.location,
              "LinkedIn profile":p.linkedin, "Total years of experience":p.years,
              "Willing to relocate?":yn(p.relocate), "Need visa sponsorship?":yn(p.sponsor),
              "Authorised to work in " + p.target + "?":p.authorised if p.authorised != "Unconfirmed" else "",
              "Gross salary expectation":p.salary, "Notice period":p.notice}
    for q in job.questions.splitlines():
        q = q.strip()
        if not q or q in fields:
            continue
        v = ""
        if re.fullmatch(r"(?:what is |please (?:enter|provide) )?(?:your )?(?:expected (?:annual )?(?:gross )?salary|salary expectations?)\??", q, re.I):
            v = p.salary
        elif re.fullmatch(r"(?:what is )?(?:your )?notice period\??", q, re.I):
            v = p.notice
        elif re.fullmatch(r"(?:tell us about yourself|professional summary)[.?]?", q, re.I):
            v = p.summary
        fields[q] = v
    return fields
