"""Rate the explicit evidence of support in one vacancy. Never infer a visa decision."""
import re

VISA = r"\b(?:visa\w*|visum\w*|sponsor\w*|work[- ]permits?|immigration|arbeitserlaubnis\w*)\b"
MOVE = r"\b(?:relocat\w*|relo package|umzug\w*|umzugs\w*|übersiedlung\w*)\b"
MOVE_OFFER = (rf"{MOVE}(?:[- ](?:financial|cost|and visa|or visa|expenses?))?[- ](?:support|package|assist\w*|benefits?|bonus|budget|allowance|provided|costs|reimburs\w*|hilfe|unterstützung|paket)"
              rf"|(?:pay for|support|assist with|help with|cover|offer|provide|unterstütz\w*|übernehmen)\s+(?:(?:full|your|international|a|the|den|beim|our|domestic|paid|for)\s+){{0,3}}{MOVE}(?! team)"
              r"|\bumzugs(?:hilfe|kostenübernahme|paket|unterstützung)\b")
NEG_MOVE = (rf"\b(?:without|no|cannot|do not|not|kein\w*|nicht)\b.{{0,26}}?{MOVE}|"
            rf"{MOVE}.{{0,35}}?(?:not (?:available|offered|provided|supported)|unavailable|nicht möglich|ausgeschlossen)")
COMPANY = (r"\b(?:company[- ](?:wide|level|policy)|other (?:jobs|teams|roles|positions)|"
           r"(?:some|select(?:ed)?|certain|eligible|specific) (?:roles|locations|positions|jobs)|"
           r"company only|company[- ]level|company policy|other offices|in general|historically|in the past|previously (?:sponsored|provided)|for other roles|unternehmensweit|einige stellen)\b")
CONDITIONAL = (r"\b(?:might|may|sometimes|could|consider\w*|potential\w*|possibly|possible|if needed|"
               r"if (?:you|eligible|applicable)|upon request|on request|when eligible|case.by.case|subject to|"
               r"depending on|not guaranteed|where applicable|where possible|if required|at (?:our|employer) discretion|"
               r"eligible for|gegebenenfalls|unter umständen|auf anfrage|je nach|im einzelfall)\b")
QUESTION = (r"\b(?:do you|will you|would you|whether you|require(?:s|d)? (?:a )?visa sponsorship|"
            r"applicants? (?:requiring|who (?:need|require))|need(?:s|ed)? (?:a )?visa sponsorship|benötigen sie)\b")
REFUSAL = (r"(?:sponsorship|visa support|work permit support).{0,28}?(?:isn't|is not|will not be|cannot be|can't be|won't be) "
           r"(?:available|offered|provided|supported|possible|an option|considered)|"
           r"(?:don't|doesn't|cannot|can't|won't|do not|unable to|not able to).{0,30}?(?:sponsor|provide a visa|support visa)|"
           r"(?:no|not|unable to|cannot|won't|don't|can't|will not|does not) (?:provide |offer |support |be providing |be offering )?(?:any )?(?:immigration|sponsorship|visa |visa$|work permit)|"
           r"kein\w* (?:visa|visum|sponsoring)|(?:visa\w*|visum\w*|sponsoring).{0,26}(?:ausgeschlossen|nicht möglich)")
RIGHTS_EXTRA = (r"(?:existing|current|unrestricted|already have|valid).{0,32}(?:right to work|work permit|work authori[sz]ation)|"
                r"(?:only|must|require\w*).{0,35}(?:authori[sz]ed to work|work authori[sz]ation|work rights|legally allowed to work)|"
                r"already (?:eligible|authori[sz]ed) to work|must (?:currently )?(?:reside|be based|live) in (?:the )?(?:eu|germany|eea)|"
                r"work (?:rights|eligibility).{0,20}required|aufenthaltstitel erforderlich|arbeitserlaubnis für deutschland vorausgesetzt")
DIRECT = (r"(?:provide|offer|give|support|assist with|help with|cover|provide support for)\s+(?:full |your |a |the )?(?:work visa|visa application|work permit|visa process|immigration process)|"
          r"visa (?:and|&) (?:relocation|immigration) (?:assistance|support)|sponsorship (?:is )?(?:provided|available|offered)|"
          r"visa[- ]?sponsoring|visumhilfe|visumsunterstützung|wir unterstützen.{0,35}(?:visum|visumverfahren)")
SCORE = {"Explicit":3,"Conditional":2,"Company only":1,"Unclear":0,"Unavailable":0,
         "Existing rights":0,"Conflicting":0}
ACTIONS = {
    "Explicit":"Confirm that the stated support applies to your location and start date.",
    "Conditional":"Ask which sponsorship conditions apply to this job.",
    "Company only":"Verify support for this vacancy with the recruiter.",
    "Unavailable":"The listing rules out support. Check your eligibility before proceeding.",
    "Existing rights":"Check the stated work or residence requirement before proceeding.",
    "Conflicting":"Resolve the conflicting mobility statements with the employer.",
    "Unclear":"Ask whether this job includes visa or work-permit support."
}


def find(pattern,text):
    return re.search(pattern,text,re.I)


def excerpt(text,pattern):
    hit=find(pattern,text)
    start=max(0,hit.start()-60) if hit else 0
    return text[start:start+220]


def inspect(lines,positive,block,rights):
    evidence={}
    relocation={}
    for raw in lines:
        line=raw.replace("’","'").replace("‑","-")
        for part in re.split(r",\s+|\s+(?:but|however|aber|whereas)\s+|\s+and\s+(?=no |we |without )",line,flags=re.I):
            if not part.strip():
                continue
            # Keep negation local. "No German required" isn't a statement about work rights.
            clause=re.sub(r"\b(?:no (?:german|deutsch|experience|relocation) (?:is )?(?:needed|required|necessary)|"
                          r"no (?:relocation|moving) (?:support|assistance|package)|kein deutsch erforderlich)\b","",part,flags=re.I)
            question=line.endswith("?") or find(QUESTION,part)
            context="Company only" if find(COMPANY,line) else "Conditional" if find(CONDITIONAL,line) else "Explicit"
            if find(MOVE,part) and not line.endswith("?") and not find(
                    r"(?:no (?:mention|evidence|information)|not (?:specified|stated|mentioned|confirmed)|unknown|unclear|unconfirmed|keine angaben)",part):
                label=("Unavailable" if find(NEG_MOVE,part) else context if find(MOVE_OFFER,part) else "Mention only")
                if find(r"(?:relocation|moving) (?:team|specialist|department|policy|manager)",part) and label=="Explicit":
                    label="Mention only"
                relocation.setdefault(label,excerpt(part,MOVE))
            if not line.endswith("?") and (find(rights,part) or find(RIGHTS_EXTRA,part)):
                evidence.setdefault("Existing rights",excerpt(part,f"(?:{rights})|(?:{RIGHTS_EXTRA})"))
            if find(r"\b(?:no|without) (?:a )?(?:visa sponsorship|sponsorship|work permit|visa) (?:is )?(?:required|needed|necessary)\b",clause):
                continue
            if not find(VISA,clause):
                continue
            if find(r"\b(?:no (?:explicit )?(?:information|mention|evidence|details)|no (?:explicit )?statement)\b",clause):
                continue
            if find(REFUSAL,clause) or find(block,clause):
                if not line.endswith("?"):
                    evidence.setdefault("Unavailable",excerpt(part,VISA))
                continue
            if question or find(r"\b(?:unstated|unknown|unclear|tbc|unverified|unconfirmed|not (?:specified|stated|mentioned|confirmed|disclosed|indicated|clear)|no information|no mention|no evidence|keine angabe\w*)\b",clause):
                continue
            if find(positive,clause) or find(DIRECT,clause):
                if find(r"(?:not|never)\s+(?:currently\s+)?(?:sponsor|offer|provide|support|assist)|(?:visa|sponsorship|immigration).{0,35}(?:not (?:part|included|covered|supported)|is excluded)",clause):
                    evidence.setdefault("Unavailable",excerpt(part,VISA))
                    continue
                if find(r"(?:sponsorship|support).{0,15}\b(?:only|limited to|conditional|restricted)\b",clause):
                    context="Conditional"
                if find(r"\b(?:sponsorship|visa support|visa assistance) (?:is )?(?:needed|required|necessary)\b",clause):
                    continue
                evidence.setdefault(context,excerpt(part,VISA))
    primary=next((x for x in ("Unavailable","Existing rights","Explicit","Conditional","Company only") if x in evidence),"Unclear")
    level="Conflicting" if primary in ("Unavailable","Existing rights") and "Explicit" in evidence else primary
    move=next((x for x in ("Unavailable","Explicit","Conditional","Company only","Mention only") if x in relocation),"Unclear")
    if "Unavailable" in relocation and "Explicit" in relocation:
        move="Conflicting"
    missing="No explicit visa support was found in the listing."
    return dict(level=level,strength=SCORE[level],evidence=evidence.get(primary,missing),
                signals=evidence,relocation=move,relocation_quote=" · ".join(dict.fromkeys(relocation.values()))[:440],
                action=ACTIONS[level])
