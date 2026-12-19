"""Describe a form and propose values locally. Only exact, approved matches may be written."""
import base64
import re
from collections import Counter
from pydantic import Field

from .domain import Model
from . import career, documents


class Control(Model):
    label:str=Field(default="",max_length=550)
    name:str=Field(default="",max_length=200)
    ident:str=Field(default="",max_length=200)
    hint:str=Field(default="",max_length=200)
    autocomplete:str=Field(default="",max_length=90)
    kind:str=Field(max_length=40)
    required:bool=False
    occupied:bool=False
    accept:str=Field(default="",max_length=450)
    maxlength:int=Field(default=-1,ge=-1,le=2147483647)
    blocked:bool=False


CONTACT={
    "first":{"first name","firstname","given name","givenname","vorname","first","legal first name"},
    "last":{"last name","lastname","family name","familyname","surname","nachname","familienname","last","legal last name"},
    "name":{"name","full name","fullname","your name","vollstandiger name","vor und nachname","applicant name","first and last name","legal name"},
    "email":{"email","e mail","email address","e mail address","email adresse","e mail adresse","emailadresse","personal email","emailaddress"},
    "phone":{"phone","phone number","mobile phone","mobile","mobil","mobile number","mobile phone number","telephone","tel","telefon","telefonnummer","handynummer","rufnummer","phonenumber","phone number with country code"},
    "linkedin":{"linkedin","linkedin url","linkedin profile","linkedin profile url","linkedin profil","linkedin profil url","linkedinurl"},
    "location":{"current location","currentlocation","current city and country","current town and country","aktueller wohnort","derzeitiger wohnort"},
}
FILES={
    "resume":{"cv","resume","curriculum vitae","lebenslauf","resume cv","cv resume","resume file","resume upload","cv file","upload cv","upload resume","attach resume","upload your resume","attach your resume","upload your cv","upload lebenslauf"},
    "letter":{"cover letter","coverletter","cover letter file","anschreiben","motivationsschreiben","upload cover letter","upload your cover letter","attach cover letter","cover letter upload","coverletterfile"},
}
LABELS={"first":"First name","last":"Last name","name":"Full name","email":"Email","phone":"Phone",
        "linkedin":"LinkedIn profile","location":"Current location","resume":"Résumé","letter":"Cover letter"}
MIMES={"pdf":"application/pdf","docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
SENSITIVE=re.compile(
    r"\b(salary|compensation|pay|income|age|birth\w*|passport|identity|nationality|visa\w*|work permit|"
    r"work author\w*|authori[sz]\w*|eligible|sponsorship|sponsor|citizen\w*|relocation|gender|race|ethnicity|"
    r"disabil\w*|religio\w*|consent|agree|privacy|terms|signature|declaration|pronouns?|veteran|password|"
    r"health|medical|genetic|diagnosis|behinderung|rasse|religion|ethnisch|krankheit|passnummer|"
    r"captcha|otp|verification|reference|referee|referral|emergency|guardian|recruiter|manager|supervisor|"
    r"spouse|employer|recommendation|notice period|country of residence|criminal|ssn|social security|"
    r"aufenthalt\w*|gehalt\w*|arbeitserlaubnis|geschlecht|geburt\w*|datenschutz|einwilligung|verfugbarkeit|"
    r"kundigungsfrist|staatsangehorigkeit|kennwort|passwort|unterschrift)\b",re.I)
TEXT_KINDS={"text","email","tel","url","textarea"}


def norm(s):
    s=re.sub(r"([a-z])([A-Z])",r"\1 \2",s)
    s=re.sub(r"\s*\((?:required|optional|pflichtfeld)\)\s*$","",s.strip().strip("* "),flags=re.I)
    return career.normalized(s.replace("_"," "))


def question_text(label):
    return re.sub(r"\s*\((?:required|optional|pflichtfeld)\)\s*$","",label.strip().strip("* "),flags=re.I).strip()


# Recognize explicit format hints at the end of a document label only.
FILE_TYPES=re.compile(r" (?:pdf|docx)(?:(?: (?:or|and|oder|und))? (?:pdf|docx))*$")


def pick_format(raw,label=""):
    accepted={s.strip().casefold() for s in raw.split(",") if s.strip()}
    suffix=FILE_TYPES.search(norm(label))
    for ext,mime in MIMES.items():
        if suffix and ext not in suffix[0].split():
            continue
        if not accepted or accepted.intersection({"."+ext,mime,"*/*","application/*"}):
            return ext
    return None


def contacts(profile):
    parts=profile.name.split()
    # Multi-part family names are intentionally left for the applicant to resolve.
    simple=len(parts)==2
    linkedin=profile.linkedin.strip()
    if not re.fullmatch(r"(?:https://)?(?:[a-z]{2,3}\.)?linkedin\.com/in/[a-zA-Z0-9_%.-]+/?",linkedin):
        linkedin=""
    elif not linkedin.startswith("https://"):
        linkedin="https://"+linkedin
    return dict(first=parts[0] if simple else "",last=parts[-1] if simple else "",name=profile.name,
                email=profile.email,phone=profile.phone,linkedin=linkedin,location=profile.location)


def classify(c):
    visible=norm(c.label)
    hints=[norm(x) for x in (c.autocomplete,c.name,c.ident,c.hint)]
    if c.blocked or c.kind not in TEXT_KINDS|{"file"}:
        return None,"Complete this control yourself"
    if c.occupied:
        return None,"Already filled"
    if any(SENSITIVE.search(s) for s in [visible,*hints]):
        return None,"Personal decision or restricted field"
    if c.kind=="file":
        visible=FILE_TYPES.sub("",visible)
    table=FILES if c.kind=="file" else ({"letter":FILES["letter"]} if c.kind=="textarea" else CONTACT)
    matched={k for k,words in table.items() if visible and visible in words}
    alternative={k for k,words in table.items() if any(v in words for v in hints)}
    if len(matched|alternative)>1:
        return None,"Conflicting field labels"
    if matched:
        key=next(iter(matched))
    elif visible:
        # A clear but unknown visible prompt must never be overridden by an ID guess.
        if c.kind in ("text","textarea") and not alternative and career.reusable(question_text(c.label)):
            return "question","Employer question"
        return None,"Unrecognised label"
    elif len(alternative)==1 and (norm(c.name) in table[next(iter(alternative))] or
          norm(c.ident) in table[next(iter(alternative))] or norm(c.autocomplete) in table[next(iter(alternative))]):
        key=next(iter(alternative))
    else:
        return None,"No reliable label"
    if c.kind in ("email","tel","url") and key!={"email":"email","tel":"phone","url":"linkedin"}[c.kind]:
        return None,"Unexpected input type"
    return key,"Visible label" if matched else "Field identifier"


def choices(prompt,company,approved):
    if not career.reusable(prompt):
        return None,[]
    w=career.tokens(prompt)-{"a","the","your","how","you","us","about","what","with","describe","experience","project","tell"}
    candidates=[]
    valid=[r for r in approved if r["current"] and r["scope"] in ("*",career.brand(company)) and career.reusable(r["question"])]
    valid.sort(key=lambda r:r["scope"]=="*")
    for row in valid:
        if row["question_key"]==career.question_key(prompt):
            return row,[]
        v=career.tokens(row["question"])-{"a","the","your","how","you","us","about","what","with","describe","experience","project","tell"}
        if w&v and len(w&v)/len(w|v)>=0.4:
            candidates.append({"question":row["question"],"answer":row["answer"]})
    return None,candidates[:2]


def review(controls,p,d,approved):
    fields=contacts(p)
    known={}
    for q,value in d["answers"].items():
        known.setdefault(career.question_key(q),set()).add(value)
    rows=[]
    for index,control in enumerate(controls):
        key,reason=classify(control)
        built={"index":index,"label":control.label or control.name or control.ident or "Unnamed field",
               "kind":control.kind,"required":control.required,"category":"manual","reason":reason,
               "key":key,"value":"","source":"","suggestions":[]}
        if key=="question":
            q=question_text(control.label)
            row,near=choices(q,d["company"],approved)
            built["suggestions"]=near
            built["importable"]=bool(career.question_key(q) not in known and len(q)<=500 and (
                q.endswith("?") or re.match(r"^(describe|explain|give|how|what|why|tell|share|beschreiben|erlautern|wie|warum|was)\b",norm(q))))
            if row and known.get(career.question_key(q),set())<={row["answer"]}:
                built.update(category="answer",value=row["answer"],source="Approved for this employer" if row["scope"]!="*" else "Approved across employers",approval_id=row["id"])
            elif row:
                built["reason"]="Job-specific answer differs. Check your kit."
            else:
                built["reason"]="Similar answer only" if near else "No exact approved answer"
        elif key in FILES:
            if control.kind=="file":
                ext=pick_format(control.accept,control.label)
                if ext:
                    filename=("Resume" if key=="resume" else "Cover_Letter")+"."+ext
                    built.update(category="document",value=filename,extension=ext,
                                 source=d["variant"]["name"] if key=="resume" else ("Saved letter" if d["custom"] else "Local letter draft"))
                else:
                    built["reason"]="Requested file format unsupported"
            else:
                built.update(category="letter",value=d["letter"],source="Saved cover letter" if d["custom"] else "Local cover letter draft")
        elif key:
            value=fields[key]
            if value:
                built.update(category="contact",value=value,source="Profile · "+LABELS[key])
            else:
                built["reason"]="Check name components" if key in ("first","last") else "Missing or invalid profile value"
        if built["category"] not in ("manual","document") and control.maxlength>=0 and len(built["value"].encode("utf-16-le"))//2>control.maxlength:
            built.update(category="manual",value="",source="",reason="Answer exceeds the field length")
        rows.append(built)
    def identity(row):
        return row["category"],row.get("approval_id") or row["key"]
    prompts=Counter(career.question_key(r["label"]) for r in rows if r["key"]=="question")
    for row in rows:
        if row.get("importable") and prompts[career.question_key(row["label"])]>1:
            row["importable"]=False
    counts=Counter(identity(r) for r in rows if r["category"]!="manual")
    for r in rows:
        if r["category"]!="manual" and counts[identity(r)]>1:
            r.update(category="manual",value="",source="",reason="Multiple matching fields. Check manually.")
    return rows


def signature(p,d,rows):
    return career.digest(p.model_dump(),d["url"],d["title"],d["company"],d["description"],d["location"],
                         d["questions"],d["variant"],d["letter"],d["status"],d["answers"],rows)


def materialize(rows,selected,p,d):
    """Construct writes exclusively from a server-built plan and an explicit subset of indices."""
    if not selected or len(set(selected))!=len(selected):
        raise ValueError("Select one or more distinct fields.")
    offered={row["index"]:row for row in rows if row["category"]!="manual"}
    if not set(selected)<=set(offered):
        raise ValueError("Only reviewed suggestions can be filled.")
    result=[]
    for index in selected:
        row=offered[index]
        if row["category"]=="document":
            if row["key"] not in ("resume","letter") or row["extension"] not in MIMES:
                raise ValueError("Unsupported document.")
            content=documents.render(p,d,row["key"],row["extension"])
            result.append(dict(index=index,file=dict(name=row["value"],mime=MIMES[row["extension"]],
                                                      data=base64.b64encode(content).decode("ascii"))))
        else:
            result.append(dict(index=index,text=row["value"]))
    return result
