"""Local career evidence, grounded resume selection and role-specific practice."""
from hashlib import sha256
import json
import re
import unicodedata

from . import insights
from .domain import contains, ordered_experience, draft
from .matching import skill_patterns

# Target names describe the vacancy. They are never substituted for held positions.
TRACKS = {
    "backend": {
        "name":"Senior Java Backend Engineer",
        "title":r"\b(?:java|spring|back[- ]?end|backendentwickler|api developer)\b",
        "terms":["Java","Spring Boot","REST APIs","OpenAPI","PostgreSQL","OAuth","JUnit","Mockito","Spring Data JPA","Microservices"],
        "themes":["backend","services","apis","pagination","transaction","authentication","workflow","payments","integration"],
        "design":"How would you keep a Spring Boot bulk import safe when a timeout causes a client to retry?",
        "outline":"Define an idempotency key, transaction boundary and duplicate policy. Explain how you would test retries and measure latency.",
        "follow":"How would you handle partial failures without losing successful records?",
    },
    "lead": {
        "name":"Lead Software Engineer / Technical Lead",
        "title":r"\b(?:lead|principal|staff|teamleiter\w*|engineering manager|technical manager|tech lead)\b",
        "terms":["Java","Microservices","OpenAPI","Spring Boot","Kafka","GitLab CI/CD","Jenkins","Kubernetes"],
        "themes":["mentor","mentored","lead","led","leadership","architecture","design","review","reviews","delivery","production","team","solution","stakeholders"],
        "design":"Two teams favour different service boundaries. How would you make and communicate the decision?",
        "outline":"Define ownership and failure boundaries, compare operational costs and agree on a reversible pilot. Explain how you would collect feedback.",
        "follow":"How would you protect delivery while mentoring a new technical owner?",
    },
    "kafka": {
        "name":"Kafka & Event-Driven Systems Specialist",
        "title":r"\b(?:kafka|confluent|event[- ]driven|streaming|event streaming|stream processing)\b",
        "terms":["Kafka","Kafka Connect","Confluent Platform","Schema Registry","Debezium","Flink","Java","Spring Boot","Kubernetes"],
        "themes":["events","event","streaming","entitlement","consumers","consumer","producers","confluent","cdc","kinesis","schema","connector","partition"],
        "design":"How would you replay a Kafka partition without applying the same business change twice?",
        "outline":"Choose a key and ordering boundary. Walk through offset commits, durable deduplication, schema compatibility and recovery after a crash.",
        "follow":"How would you isolate a bad record and confirm that consumer lag recovers?",
    },
    "cloud": {
        "name":"Cloud & Microservices Architect",
        "title":r"\b(?:cloud|architect\w*|softwarearchitekt\w*|platform|infrastructure|kubernetes|devops|sre)\b",
        "terms":["Azure","Kubernetes","Docker","Microservices","AWS","Terraform","Spring Cloud","GitLab CI/CD","Jenkins","Kafka"],
        "themes":["aks","deployed","deployment","cloud","migration","storage","blob","scaling","platform","reliability","architecture"],
        "design":"How would you move a stateful batch workflow to Kubernetes while preserving recoverability?",
        "outline":"Define checkpoints and failure domains. Discuss storage, scaling, observability, rollout and rollback. State one design you rejected.",
        "follow":"What signals would trigger a rollback during peak traffic?",
    },
    "ai": {
        "name":"AI-Enabled Enterprise Software Engineer",
        "title":r"\b(?:ai|genai|generative ai|llm|ai-assisted|artificial intelligence|copilot|agentic|machine learning|ki)\b",
        "terms":["GitHub Copilot","Generative AI","Databricks","Python","Azure","Java","REST APIs","OpenAPI"],
        "themes":["ai","genai","agent","agents","copilot","prompting","bootcamps","llm","openspec","mcp","databricks","evaluation","retrieval"],
        "design":"How would you evaluate an AI assistant that drafts changes to an enterprise codebase?",
        "outline":"Define a representative task set, a baseline and acceptance criteria. Include automated checks, data boundaries, reviewer sign-off and failure analysis.",
        "follow":"How would you detect a quality regression after changing the model?",
    },
}
TRACK_ORDER=("ai","kafka","cloud","lead","backend")


def digest(*values):
    return sha256(json.dumps(values,sort_keys=True,ensure_ascii=False,default=str).encode()).hexdigest()


def normalized(value):
    text=unicodedata.normalize("NFKD",value.casefold())
    return " ".join(re.findall(r"[\w+#]+", "".join(c for c in text if not unicodedata.combining(c))))


def tokens(value):
    return set(normalized(value).split())


def recommend(job):
    title_match=[key for key in TRACK_ORDER if re.search(TRACKS[key]["title"],job.title,re.I)]
    if title_match:
        track=title_match[0]
        return track,"Title mentions "+re.search(TRACKS[track]["title"],job.title,re.I).group(0)
    text=tokens(job.description)
    scores={k:len(text.intersection(v["themes"]))+sum(contains(job.description,t) for t in v["terms"][:4]) for k,v in TRACKS.items()}
    best=max(scores,key=scores.get)
    if scores[best]<2:
        return "backend","Default for a general engineering role"
    return best,"Closest fit to the responsibilities in the listing"


def track_view(job,p,info,override="auto"):
    recommended,reason=recommend(job)
    key=override if override in TRACKS else recommended
    template=TRACKS[key]
    # The profile is the only source for skills printed on an employer document.
    preferences=[s.casefold() for s in template["terms"]]
    matches=set(info.get("matched",[]))
    def rank(s):
        i=preferences.index(s.casefold()) if s.casefold() in preferences else 99
        return (0 if s in matches and i<99 else 1 if i<99 else 2 if s in matches else 3, i)
    skills=sorted(p.skills,key=rank)
    focus=[s for s in skills if s.casefold() in preferences or s in matches][:5]
    themes=set(template["themes"])
    def relevance(bullet):
        exact=sum(contains(bullet,s) for s in focus)
        themed=len(themes & tokens(bullet))
        emphasis=6 if key in ("lead","ai") else 3
        return 3*exact+emphasis*themed+sum(contains(bullet,s) for s in matches)
    rows=[(h,sorted(lines,key=relevance,reverse=True)) for h,lines in ordered_experience(p,[])]
    top=sorted([(h,b) for h,lines in rows for b in lines if relevance(b)],key=lambda pair:-relevance(pair[1]))[:4]
    return {"key":key,"name":template["name"],"override":override,"recommended":recommended,
            "reason":reason if override=="auto" else "Chosen for this application", "skills":skills,
            "focus":focus,"sections":rows,"summary":p.summaries.get(key,p.summary),"highlights":[{"source":h,"text":b} for h,b in top]}


def records(db,p):
    out=[]
    patterns=skill_patterns(tuple(p.skills))
    def add(uid,source,text,tag="",custom=False):
        terms=[key for key,pattern in patterns if pattern.search(text)]
        tags=list(dict.fromkeys([*terms,*[v.strip() for v in tag.split(",") if v.strip()]]))
        out.append(dict(id=uid,source=source,text=text,tags=tags,custom=custom))
    if p.summary:
        add("summary","Profile summary",p.summary)
    for i,(head,lines) in enumerate(ordered_experience(p,[])):
        for n,line in enumerate(lines):
            add(f"role-{i}-{n}",head,line)
    for row in db.execute("SELECT * FROM stories ORDER BY id DESC"):
        add("story-"+str(row["id"]),row["title"],row["body"],row["tags"],True)
    return out


def find_records(entries,query):
    wanted=tokens(query)
    scored=[]
    for record in entries:
        text=record["source"]+" "+record["text"]+" "+" ".join(record["tags"])
        words=tokens(text)
        if not all(any(word.startswith(q) for word in words) for q in wanted):
            continue
        scored.append((len(wanted & words)+int(normalized(query) in normalized(text)),record))
    return [r for _,r in sorted(scored,key=lambda x:-x[0])]


def profile_id(p):
    return digest(p.model_dump())


def question_key(q):
    # Preserve numbers, negation and syntax (C++ and C# must stay different).
    return " ".join(unicodedata.normalize("NFKC",q).casefold().split()).rstrip(".? ")


RESTRICTED=re.compile(r"\b(?:linkedin|contact|phone|location|linkedin profile|salary|compensation|pay|bonus|equity|income|wage|currency|sponsor\w*|permits?|visas?|authori[sz]\w*|right to work|residen\w*|citizen\w*|nationality|years?|months?|age|birth\w*|notice|availability|available|start date|relocat\w*|disabil\w*|gender|demographic\w*|consent|agree|confirm|attest|certify|ethnic\w*|religio\w*|veteran\w*|eligib\w*|legal\w*|address|e-?mail|phone|contact|name|passport|criminal|race|personal data|gehalt\w*|visum|arbeitserlaubnis|kundigungsfrist|jahre\w*|einwilligung|geschlecht)\b",re.I)
CROSS_COMPANY=re.compile(r"\b(?:your company|this company|here|your team|our team|our company|why us|this role|this position|this opportunity|this job|joining us|our product|our mission|our values|our business|unsere\w*|unserem|bei uns)\b",re.I)


def reusable(q):
    return len(q)>=8 and not RESTRICTED.search(q) and not RESTRICTED.search(normalized(q)) and not re.match(r"^(are|do|did|have|has|will|would|can|is|may) you\b",q,re.I)


def brand(value):
    return " ".join(unicodedata.normalize("NFKC",value).casefold().split())


def eligible_across(company,q,answer):
    name=brand(company)
    return (bool(name) and not CROSS_COMPANY.search(q+" "+answer)
            and not any(name in brand(x) for x in (q,answer)))


def approved(db,p):
    result=[]
    fingerprint=profile_id(p)
    for row in db.execute("SELECT * FROM approved_answers ORDER BY id DESC"):
        value=dict(row)
        value["current"]=value.pop("fingerprint")==fingerprint and p.verified
        result.append(value)
    return result


def question_list(job):
    return list(dict.fromkeys(v.strip() for v in job.questions.splitlines() if v.strip()))


def suggested_answers(job,info,overrides,rows):
    suggestions={}
    labels={}
    records=[r for r in rows if r["current"] and r["scope"] in ("*",brand(job.company))]
    records.sort(key=lambda r:r["scope"]=="*")
    for q in question_list(job):
        if not reusable(q) or q not in info["answers"]:
            continue
        exact=next((r for r in records if r["question_key"]==question_key(q)),None)
        if exact and q not in overrides:
            info["answers"][q]=exact["answer"]
            labels[q]=exact["id"]
        stop={"how","your","you","with","what","for","the","and","describe","experience","about","have","tell","us","one","project","example","did","please","use"}
        words=tokens(q)-stop
        candidates=[]
        for r in records:
            other=tokens(r["question"])-stop
            overlap=len(words&other)/max(1,len(words|other))
            if r is exact or (words&other and overlap>=0.33):
                candidates.append((2 if r is exact else overlap,r))
        if candidates:
            suggestions[q]=[{"id":r["id"],"question":r["question"],"answer":r["answer"],"exact":r is exact}
                            for _,r in sorted(candidates,key=lambda pair:-pair[0])[:3]]
    info["reuse"]={"auto":labels,"suggestions":suggestions,
                   "allowed":[q for q in question_list(job) if reusable(q) and q in info["answers"]]}


DRILLS={
    "kafka":"Walk through a failed consumer retry, duplicate delivery and a replay. Explain the offset and idempotency decisions.",
    "kubernetes":"Sketch a rolling deployment. Explain readiness, resource limits and how to roll back an unhealthy release.",
    "terraform":"Describe a change from plan to apply, then explain state locking, review and recovery.",
    "redis":"Compare cache-aside with a database read. Describe expiry, invalidation and a hot-key failure.",
    "kotlin":"Translate a small Java service to Kotlin. Cover null handling, data classes and interoperability.",
    "python":"Write a small paginated API client with bounded retries, tests and structured logging.",
    "postgresql":"Read an execution plan and justify one index. Explain write cost and transaction isolation.",
    "spring boot":"Explain transaction boundaries in a batch service and test the failure path.",
    "azure":"Design a retryable file transfer using managed identity and observable checkpoints.",
    "docker":"Build a small non-root service image and explain dependency caching and runtime configuration.",
    "generative ai":"Design an evaluation dataset, measure unsupported claims and describe what should stay under human review.",
    "graphql":"Sketch a typed query for one screen and compare pagination and resolver performance with REST."
}


def gap_plan(info,p):
    work="\n".join([p.experience,p.summary])
    rows=[]
    for skill in dict.fromkeys([*info["required_gaps"],*info["gaps"],*info["optional"],*info["matched"]]):
        if skill in info["required_gaps"]:
            level="Required"
        elif skill in info["gaps"]:
            level="Core"
        elif skill not in p.skills:
            level="Optional"
        elif not contains(work,skill):
            level="Needs an example"
        else:
            continue
        action=DRILLS.get(skill.casefold(),f"Prepare a small {skill} example. Explain the trade-offs, a likely failure and how you would test it.")
        if level=="Needs an example":
            action=f"Identify a real {skill} project, your contribution and a result you can substantiate."
        rows.append(dict(skill=skill,level=level,action=action))
    return rows


def trends(jobs):
    groups={}
    for j in jobs:
        if j["queue"] not in {"Candidate","Review","Below threshold"}:
            continue
        for s in set(j["gaps"]):
            entry=groups.setdefault(s,{"skill":s,"count":0,"required":0,"jobs":[]})
            entry["count"]+=1
            entry["required"]+=int(s in j["required_gaps"])
            entry["jobs"].append({"id":j["id"],"company":j["company"],"title":j["title"]})
    return sorted(groups.values(),key=lambda g:(-g["required"],-g["count"],g["skill"]))


def study(job,info,stories):
    template=TRACKS[info["variant"]["key"]]
    cards=[dict(topic="System design",question=template["design"],guide=template["outline"],follow=template["follow"],evidence="")]
    examples=info["variant"]["highlights"]
    for item in stories:
        if item["custom"] and any(contains(item["text"]+" "+",".join(item["tags"]),s) for s in info["matched"]):
            examples=[{"source":item["source"],"text":item["text"]},*examples]
            break
    for i,topic in enumerate(["Delivery","Collaboration"]):
        quote=examples[i] if len(examples)>i else None
        if not quote and i:
            continue
        cards.append(dict(topic=topic,question=("What technical decision did you own, and why?" if not i else "How did you bring another team into the decision and handle disagreement?"),
                          guide=("Explain the situation, your responsibility, the action you took and the outcome. Use only results you can verify." if not i else "Describe the other team's constraints. Explain the trade-off, how you reached a decision and how you checked the outcome."),
                          follow=("Which alternative would you reconsider today?" if not i else "What changed after you heard feedback?"),
                          evidence=(quote["source"]+" — "+quote["text"]) if quote else "Choose one verified example from your profile."))
    if info["gap_plan"]:
        gap=info["gap_plan"][0]
        cards.append(dict(topic="Skill practice",question=f"How would you approach a first production task involving {gap['skill']}?",
                          guide=gap["action"],follow="Which parts have you done yourself, and which would be new?",evidence=""))
    cards.append(dict(topic="Ask the team",question=f"What would success in the first 90 days look like for the {job.title} at {job.company}?",
                      guide="Ask which service, project or operational metric would be yours to own.",follow="Who would review and support that work?",evidence=""))
    return cards


def employer_excerpt(job):
    lines=[s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+",job.description) if len(s.strip())>=25]
    lines=[line for line in lines if not re.search(r"sponsor|visa|work permit",line,re.I)]
    featured=[s for s in lines if re.search(r"\b(we|our|company|team|mission|wir|unser\w*)\b",s,re.I) or job.company.casefold() in s.casefold()]
    return list(dict.fromkeys(s[:300] for s in featured+lines))[:3]


def support(db,idx):
    row=db.execute("SELECT data FROM preparation WHERE job=?",(idx,)).fetchone()
    return json.loads(row[0]) if row else {}


def put_support(db,idx,fields):
    db.execute("INSERT OR REPLACE INTO preparation VALUES (?,?)",(idx,json.dumps(fields)))
    db.execute("DELETE FROM packets WHERE job=?",(idx,))


def context_id(job,p,variant):
    return digest(job.model_dump(),profile_id(p),variant["key"])


def enhance(db,row,p,info):
    from .domain import Job
    job=Job.model_validate_json(row["data"])
    meta=support(db,row["id"])
    variant=track_view(job,p,info,meta.get("track","auto"))
    info["variant"]=variant
    info["context_version"]=context_id(job,p,variant)
    if not row["letter"]:
        info["letter"]=draft(job,p,info)
    suggested_answers(job,info,json.loads(row["response"]),approved(db,p))
    info["gap_plan"]=gap_plan(info,p)
    info["audit"]=insights.resume_audit(job,p,info)
    info["mobility_question"]=insights.recruiter_question(job,info,p)
    info["practice"]=insights.practice(job,info)+study(job,info,records(db,p))
    research=meta.get("research",{})
    own=meta.get("own",{})
    info["company_info"]={
        "excerpts":employer_excerpt(job),
        "web":research if research.get("employer")==brand(job.company) else {},
        "own":own if own.get("employer")==brand(job.company) else {}
    }
    interview=meta.get("interview",{})
    info["interview"]=interview if interview.get("context")==context_id(job,p,variant) else {}
    info["old_interview"]=bool(interview and not info["interview"])
    return info
