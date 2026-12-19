"""Explainable application triage. Only supported, sufficiently detailed roles enter preparation."""
import re
from functools import lru_cache
from . import mobility, priority
from .domain import ALIASES, CATALOGUE, GERMANY, ROLE, channel, assist_url

WEIGHTS = {"Core skills":30, "Experience":20, "Visa and relocation":20,
           "Seniority":15, "Languages":10, "Salary":5}
LEVELS = ["None","A1","A2","B1","B2","C1","C2"]
LEVEL = r"\b([abc][12])\b"
JUNIOR = r"\b(?:junior|jr|trainee|intern|internship|werkstudent\w*|praktik\w*|student|ausbildung|entry[- ]level|new grad(?:uate)?|graduate programme)\b"
SENIOR = r"\b(?:senior|sr|lead|staff|principal|architect|softwarearchitekt\w*|teamleiter\w*|leiter\w*|head of)\b"
OPTIONAL = r"nice[- ]to[- ]have|good to have|preferred|optional|a (?:bonus|plus)|bonus points|desirable|beneficial|helpful|ideally|not (?:a )?(?:must|required|mandatory|essential)|wünschenswert|von vorteil|idealerweise|kein muss|gern gesehen"
MANDATORY = r"\b(?:must(?:[- ]have)?|mandatory|required|necessary|essential|minimum|erforderlich|zwingend|voraussetzung|vorausgesetzt|notwendig)\b"
NEG = r"\b(?:no|without|cannot|can't|unable to|do not|does not|will not|won't|not able to|not offering|kein\w*|nicht)\b"
SUPPORT = r"\b(?:sponsor\w*|vis(?:a|um)\w*|work permit\w*|arbeitserlaubnis\w*)\b"
BLOCK = rf"{NEG}.{{0,35}}?{SUPPORT}|{SUPPORT}.{{0,40}}?(?:not (?:currently )?(?:offered|possible|available|provided|supported)|unavailable|nicht (?:möglich|angeboten|verfügbar))"
POS = (r"\b(?:visa|work permit|immigration)[ -](?:sponsor\w*|support|assistance|provided|reimbursement)|"
       r"\bsponsor(?:s|ing)? (?:a |your |work )?visas?\b|\b(?:provide|offer|provides|offers) sponsorship\b|"
       r"\bvis(?:a|um)[ -]?(?:sponsoring|sponsorship|unterstützung)|unterstütz\w*.{0,38}(?:visum|visumverfahren|visumantrag|arbeitserlaubnis)")
RIGHTS = (r"(?:must|need to|required to|should) (?:already )?(?:have|hold|possess|be (?:legally )?(?:authori[sz]ed|eligible)).{0,65}?(?:work|permit)|"
          r"(?:valid work permit|right to work|work authori[sz]ation|existing work permit).{0,35}(?:required|mandatory|essential)|"
          r"(?:only|already).{0,26}(?:resident|residing|based|living|located) in (?:germany|the eu)|"
          r"(?:must|need to).{0,24}(?:reside|live|be based|be located) in (?:germany|the eu)|"
          r"(?:bereits|gültige|bestehende).{0,32}(?:arbeitserlaubnis|wohnhaft|arbeitserlaubnis)|(?:wohn[s]?itz|arbeitserlaubnis|aufenthaltstitel).{0,40}(?:pflicht|notwendig|vorausgesetzt|erforderlich)|"
          r"(?:eu|german) (?:citizenship|passport|citizens only)|(?:germany|eu) residents only")


def has(pattern, text):
    return re.search(pattern, text, re.I)


def parts(text):
    return [s.strip(" \t•-") for s in re.split(r"(?<=[.!?])\s+|[\n;•]+",text) if s.strip(" \t•-")]


def mobility_result(result):
    signals=result["signals"]
    old={code:signals[label] for label,code in [("Unavailable","Blocked"),("Existing rights","Check eligibility"),
         ("Explicit","Support mentioned")] if label in signals}
    code=next(iter(old),"Unclear")
    return code,result["evidence"],old


def visa_check(description):
    return mobility_result(mobility.inspect(parts(description),POS,BLOCK,RIGHTS))


@lru_cache(maxsize=24)
def skill_patterns(skills):
    terms = {s.casefold():s for s in CATALOGUE}
    terms.update({s.casefold():s for s in skills})
    aliases = {k.casefold():v for k,v in ALIASES.items()}
    return [(name,re.compile(r"(?<!\w)(?:"+aliases.get(name.casefold(),re.escape(name))+r")(?!\w)",re.I)) for name in terms.values()]


def skill_sets(job,p):
    core, extras, required = [job.title], [], []
    section = ""
    for line in parts(job.description):
        if len(line)<48 and (line.endswith(":") or has(r"^(?:nice to have|requirements|qualifications|optional|must haves?|anforderungen|dein profil|benefits)$",line)):
            section = "bonus" if has(OPTIONAL,line) else "must" if has(r"requirements|must|anforderungen",line) else ""
            continue
        line=re.sub(r"(required|mandatory|erforderlich|preferred|optional|wünschenswert)\s*,\s*",r"\1 while ",line,flags=re.I)
        for clause in re.split(r",?\s+(?:while|whereas|but|aber)\s+|(?i:(?:,\s*|\s+)(?=(?:nice to have|optional|bonus points|idealerweise)\s*:))",line):
            if has(OPTIONAL,clause) or (section=="bonus" and not has(MANDATORY,clause)):
                extras.append(clause)
            else:
                core.append(clause)
                if section=="must" or has(MANDATORY,clause):
                    required.append(clause)
    texts = ["\n".join(s) for s in (core,extras,required)]
    sets = [{k for k,rx in skill_patterns(tuple(p.skills)) if rx.search(t)} for t in texts]
    return sets[0],sets[1]-sets[0],sets[2]


def languages(lines,p):
    checks = []
    for key,language,pattern in (('german','German',r'\bgerman\b|\bdeutsch(?:kenntnisse|sprachig\w*|e[nr]?)?\b'),
                                 ('english','English',r'\benglish\b|\benglisch(?:kenntnisse|sprachig\w*)?\b')):
        for line in lines:
            for clause in re.split(r"[,/]|\s+(?:and|und|but|aber)\s+",line,flags=re.I):
                if not has(pattern,clause) or has(OPTIONAL,clause) or has(r"\b(?:no|without|kein\w*)\b.{0,20}(?:german|english|deutsch|englisch)|nicht erforderlich|not needed",clause):
                    continue
                level = has(LEVEL,clause)
                if not level and not has(r"fluency|fluent|native|proficien|sprach|fließend|fliessend|verhandlungssicher|kenntnisse|speak|language skills|command of|spoken|speaking|excellent|german required|english required|(?:german|english) is (?:a must|required|mandatory)",clause):
                    continue
                if has(r"citizen|passport|residen|company|office|market|customer|banking",clause) and not level:
                    continue
                actual = getattr(p,key)
                target = level[1].upper() if level else None
                passed = bool(target and actual in LEVELS and LEVELS.index(actual)>=LEVELS.index(target))
                checks.append((passed,language+" "+(target or "proficiency")+" · "+clause[:115]))
    return checks


def euro_range(text):
    """Conservative explicit EUR annual ranges. Never convert currencies or assume monthly pay."""
    for line in parts(text):
        if not has(r"€|\beur\b",line) or has(r"monthly|per month|hour|tagessatz|monat|per day",line):
            continue
        if not has(r"annual|year|p\.?a\.?|jähr|jahr|salary|gehalt|compensation",line):
            continue
        amounts=[]
        for m in re.finditer(r"(?<![\w.])(\d{2,3}(?:[., ]\d{3})|\d{5,6}|\d{2,3}\s?[kK])(?!\w)",line):
            value=re.sub(r"[., ]","",m[1].lower())
            amounts.append(int(value[:-1])*1000 if value.endswith("k") else int(value))
        if amounts and (len(amounts)==2 or has(r"up to|bis zu|maximum",line)):
            return max(amounts)
    return None


def evaluate(job,p):
    text=job.description
    lines=parts(text)
    core,extra,hard=skill_sets(job,p)
    known=set(p.skills)
    matched=[s for s in p.skills if s in core|extra]
    gaps=sorted(core-known)
    support=mobility.inspect(lines,POS,BLOCK,RIGHTS)
    visa,evidence,signals=mobility_result(support)
    preference=priority.priorities(job,lines,support,OPTIONAL)
    place=bool(has(GERMANY,job.location)) if p.target.casefold() in ("germany","deutschland") else p.target.casefold() in job.location.casefold()
    role=bool(has(ROLE,job.title))
    jr=bool(has(JUNIOR,job.title))
    senior=bool(has(SENIOR,job.title))
    lang=languages(lines,p)
    years=[int(m[1]) for line in lines if not has(OPTIONAL,line)
           for m in re.finditer(r"\b(\d{1,2})\+?\s*(?:years?(?:'|’)?(?:\s+of)?\s+(?:relevant |professional |work |industry |commercial |software )?experience|jahre[n]?\s+(?:berufs)?erfahrung)",line,re.I)]
    stated=has(r"^\d+(?:\.\d+)?",p.years)
    min_years=max(years,default=0)
    experience_ok=(float(stated[0])>=min_years if min_years and stated else None)
    salary_max=euro_range(text)
    pay_ok=salary_max>=p.minimum_eur if salary_max and p.minimum_eur else None
    conflict=p.sponsor and visa=="Blocked"
    blockers, review = [], []
    if conflict: blockers.append("Sponsorship conflict")
    if jr: blockers.append("Junior or training role")
    if not place: review.append("Check target location")
    if not role: review.append("Check role type")
    if "Check eligibility" in signals:
        if has(r"resid|located|based|wohn|citizen|passport|live in",signals["Check eligibility"]) or p.authorised!="Yes":
            review.append("Check residence or work rights")
    if not p.relocate and place and p.target.casefold() not in p.location.casefold():
        review.append("Check relocation or remote eligibility")
    if p.sponsor and visa not in ("Support mentioned","Blocked"):
        review.append("Verify sponsorship")
    if preference["check"]:
        review.append("Verify specialist AI experience separately from overall years")
    if p.sponsor and support["level"]=="Conflicting":
        review.append("Resolve conflicting sponsorship statements")
    if not (known & core): review.append("Check core skills")
    if hard-known: review.append("Check required skills · "+", ".join(sorted(hard-known)))
    if min_years and not experience_ok: review.append(f"Check experience · {min_years}+ years")
    if pay_ok is False: review.append("Published pay below minimum")
    for ok,reason in lang:
        if not ok: review.append("Review "+reason)
    if len(text)<50 or job.company=="Confirm employer":
        review.insert(0,"Complete the listing")
    tech=len(known & core)/len(core) if core else 0
    # Missing data is excluded from the denominator and shown explicitly.
    ratios=[tech, None if experience_ok is None else int(experience_ok),
            0 if conflict else 1 if (not p.sponsor or visa=="Support mentioned") else None,
            0 if jr else 1 if senior else None,
            None if not lang else sum(ok for ok,_ in lang)/len(lang),
            None if pay_ok is None else int(pay_ok)]
    factors={key:None if r is None else round(value*r,1) for (key,value),r in zip(WEIGHTS.items(),ratios)}
    available=sum(WEIGHTS[k] for k,v in factors.items() if v is not None)
    raw=round(100*sum(v for v in factors.values() if v is not None)/available)
    score=None if len(text)<50 else min(raw,49 if blockers else 79 if review else 100)
    decision="Excluded" if blockers else "Review" if review else "Eligible"
    return dict(score=score, mobility=support, preference=preference, matched=matched, gaps=gaps, optional=sorted(extra), required_gaps=sorted(hard-known),
                role=role,place=place,visa=visa,evidence=evidence,conflict=conflict,decision=decision,
                reasons=blockers+review,factors=factors,available=available,minimum_years=min_years,
                max_eur=salary_max,languages=[r for _,r in lang],
                channel=channel(job.url),assist=assist_url(job.url))
