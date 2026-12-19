"""Evidence drawn from the selected résumé and the saved listing, independent of external AI."""
import re
from . import matching, priority


def resume_audit(job,p,info):
    core,bonus,required=matching.skill_sets(job,p)
    variant=info["variant"]
    # Use only what actually appears in this variant. Exclude aspirational target titles and private stories.
    patterns=dict(matching.skill_patterns(tuple(p.skills)))
    bullets=[(company,text) for company,lines in variant["sections"] for text in lines]
    items=[]
    for term in sorted(core|bonus,key=lambda t:(t not in required,t in bonus,t.casefold())):
        rx=patterns[term]
        proof=next(((source,line) for source,line in bullets if rx.search(line)),None)
        listed=any(rx.search(value) for value in [variant["summary"],*variant["skills"]])
        tier="Required" if term in required else "Optional" if term in bonus else "Core"
        items.append(dict(term=term,tier=tier,level="Example" if proof else "Listed" if listed else "Missing",
                          source=proof[0] if proof else "",example=proof[1] if proof else ""))
    active=[r for r in items if r["tier"]!="Optional"]
    covered=sum(r["level"]!="Missing" for r in active)
    backed=sum(r["level"]=="Example" for r in active)
    return dict(items=items,total=len(active),covered=covered,backed=backed,
                coverage=round(100*covered/len(active)) if active else None,
                missing=[r["term"] for r in active if r["level"]=="Missing"],
                needs_example=[r["term"] for r in active if r["level"]=="Listed"])


def recruiter_question(job,info,p):
    if not p.sponsor or info["mobility"]["level"] in ("Unavailable","Existing rights"):
        return ""
    return (f"Hello,\n\nI’m interested in the {job.title} position at {job.company}. "
            +(f"I’m currently based in {p.location}. " if p.location else "")
            +f"Does this specific opening include employer support for obtaining a work permit in {p.target}? "
            +"Could you also clarify which relocation costs, if any, are covered?\n\nThank you"
            +(",\n"+p.name if p.name else "."))


def practice(job,info):
    """A role-specific scenario plus a project drill. Avoid implying an employer uses a given design."""
    text=job.title+"\n"+job.description
    cards=[]
    if re.search(priority.AI,text,re.I):
        scenario="An AI workflow proposes a change that needs approval. How would you keep a retry from executing the change twice?"
        guide="Separate planning and execution. Bind approval to a versioned action, restrict tools, deduplicate writes and measure incorrect actions on a replay set."
        probe="How would you detect a regression after changing a model or a tool description?"
    elif re.search(r"payment|settle|reconcil|zahlungsverkehr|trading",text,re.I):
        scenario="A payment event arrives twice while a settlement report is being generated. How would you keep balances and the report consistent?"
        guide="Define the business key and reporting cut-off. Walk through transaction isolation, duplicate handling, reconciliation and replay."
        probe="Which signal would distinguish late events from lost transactions?"
    elif re.search(priority.STREAM,text,re.I):
        scenario="You need to migrate a streaming consumer while live producers keep writing. How do you verify that no events go missing?"
        guide="Compare offsets per partition, shadow outputs, schema compatibility, business totals and rollback conditions."
        probe="How would you handle one very hot partition?"
    elif re.search(r"entitlement|identity|oauth|authentication|access control",text,re.I):
        scenario="A user loses access while a cache is refreshing. How would you keep stale permissions from granting access?"
        guide="Discuss revocation, version checks, cache invalidation, fail-closed decisions, audit trails and concurrency tests."
        probe="How do you test revocation across several service instances?"
    else:
        topic=next(iter(info["matched"]), "the main service")
        scenario=f"A release involving {topic} doubles the 99th percentile latency. How would you isolate the cause?"
        guide="Define the user symptom. Compare deploys and traces, test one bottleneck at a time and set a rollback threshold."
        probe="How would you reproduce the issue under realistic load?"
    cards.append(dict(topic="Role exercise",question=f"For {job.title} at {job.company} · "+scenario,
                      guide=guide,follow=probe,evidence="Hypothetical exercise based on the saved vacancy."))
    proof=next((r for r in info["audit"]["items"] if r["level"]=="Example" and r["tier"]!="Optional"),None)
    if proof:
        cards.append(dict(topic="Project walkthrough",question=f"Which part of your {proof['term']} work best prepares you for {job.title}?",
                          guide="Explain your own contribution, a rejected option and the result you can substantiate. Omit confidential identifiers.",
                          follow="What would you change at ten times the volume?",
                          evidence=proof["source"]+" — "+proof["example"]))
    check=info["preference"]["check"]
    if check:
        cards.append(dict(topic="Experience check",question="Which part of the specialist requirement can you demonstrate in production?",
                          guide="Separate hands-on production delivery from prototypes, internal training and overall software experience.",
                          follow="What evidence would establish your scope and dates?",evidence=check))
    return cards
