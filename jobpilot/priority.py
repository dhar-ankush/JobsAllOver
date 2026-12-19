"""Preference rules for this search. They never promote a blocked job to the shortlist."""
import re

AI=r"\b(?:agentic(?: AI)?|AI agents?|KI[- ]Agent\w*|LLMs?|GenAI|generative (?:AI|KI)|artificial intelligence|MCP|model context protocol|AI (?:platform|workflow|enablement|orchestration|engineer\w*)|RAG pipeline\w*|developer (?:tools|productivity)|Copilot|LangGraph)\b"
STREAM=r"\b(?:Kafka|Confluent|event[- ](?:streaming|driven)|stream processing|Ereignisverarbeitung)\b"
ENTERPRISE=r"\b(?:Java|Spring(?: Boot)?|backend|back-end|microservices?|distributed systems|verteilte Systeme|enterprise|platform|software|entwickler\w*|architect\w*|lead)\b"
FINANCE=r"\b(?:fintech|banks?|banking|bankengruppe|payments?|settlement|wealth management|trading|capital markets|financial services|zahlungsverkehr|wertpapier\w*|kredit\w*|finanz\w*|UBS|N26|DKB|KfW|Commerzbank|Solaris|Scalable (?:Capital|GmbH)|ING Deutschland|ING DiBa)\b"
SPECIALIST=(r"\b(?:model training|training (?:large |deep |machine learning |ML |foundation )?models?|training (?:ML|LLM)s?|"
            r"fine[- ]tuning (?:LLMs?|large language models)|production (?:ML|machine learning|AI agents?|agentic AI)|"
            r"deploying (?:AI )?agents? (?:in|to) production|MLOps)\b")
AI_YEARS=r"\b\d{1,2}\+?\s*(?:years?|jahre\w*)\b.{0,65}\b(?:AI agents?|LLMs?|agentic|ML|machine learning|generative AI|GenAI|MCP)\b"


def priorities(job,lines,mobility,optional):
    relevant=[job.title,*[s for s in lines if not re.search(optional,s,re.I)]]
    text="\n".join(relevant)
    def has(pattern):
        return bool(re.search(pattern,text,re.I))
    finance=bool(re.search(FINANCE,job.company+" "+text,re.I))
    labels=[]
    points=0
    for hit,label,weight in [(has(AI) and has(ENTERPRISE),"Enterprise AI",12),
                             (has(STREAM),"Event streaming",6),
                             (has(r"\b(?:Java|Spring Boot)\b"),"Java / Spring",5),
                             (finance,"Financial services",6),
                             (mobility["relocation"]=="Explicit","Relocation support",5),
                             (has(r"(?:working language is english|english[- ]speaking team|no german required|arbeitssprache englisch)"),"English indicated",2)]:
        if hit:
            labels.append(label)
            points+=weight
    check=next((s[:230] for s in relevant if re.search(SPECIALIST,s,re.I) or re.search(AI_YEARS,s,re.I)),"")
    return dict(bonus=points,labels=labels,check=check)
