"""Local review queue. Imports never modify a job or send an email."""
from datetime import date, datetime, timedelta
from hashlib import sha256
import re
from typing import Literal
from fastapi import APIRouter
from pydantic import Field, StrictBool
from . import sources
from .domain import Model
from .storage import connect, row_for, model, transition, event

router=APIRouter(prefix="/api/{mode}/followups")
Mode=Literal["demo","live"]
RULES=[
 ("Decision",r"unfortunately|not moving forward|unsuccessful|rejection|absage|abgelehnt"),
 ("Assessment",r"assessment|coding test|coding challenge|take.home|aufgabe|eignungstest"),
 ("Interview",r"interview|vorstellungsgespräch|kennenlerngespräch"),
 ("Offer",r"job offer|offer letter|employment offer|vertragsangebot"),
 ("Receipt",r"application received|received your application|thank you for applying|application submitted|eingangsbestätigung|eingang ihrer bewerbung"),
]
QUERY='in:inbox newer_than:10d {subject:application subject:interview subject:assessment subject:"coding challenge" subject:"job offer" subject:"offer letter" subject:Bewerbung subject:Vorstellungsgespräch subject:Absage subject:Vertragsangebot subject:Kennenlerngespräch subject:Eignungstest subject:"coding test" subject:"employment offer"}'


class Entry(Model):
    subject:str=Field(min_length=1,max_length=350)
    sender:str=Field(default="",max_length=150)
    due:date|None=None
    job:int|None=None


class Permission(Model):
    confirmed:StrictBool=False


class Edit(Model):
    revision:int
    state:Literal["Review","Planned","Done","Dismissed"]
    due:date|None=None
    job:int|None=None
    stage:Literal["","Applied","Interview","Offer","Closed"]=""
    expected:str=""
    confirmed:StrictBool=False


def detect(subject):
    kind=next((k for k,pattern in RULES if re.search(pattern,subject,re.I)),"Follow-up")
    dates=re.findall(r"\b(?:\d{4}-\d\d-\d\d|\d{1,2}\.\d{1,2}\.\d{4})\b",subject)
    if len(dates)==1:
        try:
            value=dates[0]
            return kind,datetime.strptime(value,"%d.%m.%Y" if "." in value else "%Y-%m-%d").date()
        except ValueError:
            pass
    return kind,None


def norm(s):
    return " ".join(re.findall(r"\w+",s.casefold()))


def match(text,jobs):
    text=" "+norm(text)+" "
    hits=[(idx,j) for idx,j in jobs if len(norm(j.company))>=3 and " "+norm(j.company)+" " in text]
    if len(hits)>1:
        hits=[(idx,j) for idx,j in hits if " "+norm(j.title)+" " in text]
    return hits[0][0] if len(hits)==1 else None


def insert(db,e,source,identity):
    if e.job is not None:
        row_for(db,e.job)
    kind,suggested=detect(e.subject)
    due=e.due or suggested
    key=sha256((source+"|"+identity).encode()).hexdigest()
    return db.execute("""INSERT INTO followups(fingerprint,source,subject,sender,kind,due,job)
        VALUES(?,?,?,?,?,?,?) ON CONFLICT(fingerprint) DO NOTHING""",
        (key,source,e.subject,e.sender,kind,due.isoformat() if due else "",e.job)).rowcount


@router.get("")
def listing(mode:Mode):
    with connect(mode) as db:
        jobs=[(r["id"],model(r)) for r in db.execute("SELECT * FROM jobs")]
        rows=[dict(r) for r in db.execute("""SELECT id,source,subject,sender,kind,due,job,state,revision
            FROM followups ORDER BY due='',due,id DESC""")]
        for item in rows:
            item["suggestion"]=None if item["job"] else match(item["subject"]+" "+item["sender"],jobs)
        return rows


@router.post("")
def add(mode:Mode,e:Entry):
    with connect(mode) as db:
        return {"added":insert(db,e,"Manual",e.model_dump_json())}


def gmail():
    messages=sources.gmail_service().users().messages()
    result=messages.list(userId="me",q=QUERY,maxResults=40).execute()
    records=[]
    skipped=0
    for m in result.get("messages",[]):
        try:
            data=messages.get(userId="me",id=m["id"],format="metadata",
                metadataHeaders=["From","Subject"],fields="payload/headers").execute()
            headers={v["name"].lower():v["value"] for v in data["payload"]["headers"]}
            records.append((m["id"],Entry(subject=headers["subject"][:350],sender=headers.get("from","")[:150])))
        except Exception:
            skipped+=1
    return records,skipped,bool(result.get("nextPageToken"))


@router.post("/import")
def fetch(mode:Mode,consent:Permission):
    if not consent.confirmed:
        raise ValueError("Confirm the import first.")
    if mode=="demo":
        today=date.today()
        records=[("a",Entry(subject="Interview · Blue Peak · "+today.isoformat())),
                 ("b",Entry(subject="Fern Logistics · Coding challenge due "+(today+timedelta(days=2)).isoformat())),
                 ("c",Entry(subject="Eingang Ihrer Bewerbung bei Northstar Pay"))]
        skipped,more=0,False
    else:
        try:
            records,skipped,more=gmail()
        except Exception:
            raise ValueError("Could not read Gmail. Check Setup-Gmail.cmd and your connection.") from None
    with connect(mode) as db:
        added=sum(insert(db,e,"Sample" if mode=="demo" else "Gmail",key) for key,e in records)
    return dict(added=added,duplicates=len(records)-added,skipped=skipped,more=more)


@router.put("/{idx}")
def revise(mode:Mode,idx:int,e:Edit):
    if e.state=="Planned" and not (e.job and e.due):
        raise ValueError("Choose a job and date to plan this action.")
    with connect(mode) as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT * FROM followups WHERE id=? AND revision=?",(idx,e.revision)).fetchone()
        if not row:
            raise ValueError("This item changed. Refresh before editing.")
        job=row_for(db,e.job) if e.job is not None else None
        if e.stage:
            if not job or not e.confirmed or e.state=="Dismissed" or job["status"]!=e.expected:
                raise ValueError("Confirm the current job and stage first. Refresh if they changed.")
        due=e.due.isoformat() if e.due else ""
        db.execute("UPDATE followups SET job=?,due=?,state=?,revision=revision+1 WHERE id=?",
                   (e.job,due,e.state,idx))
        if e.stage:
            transition(db,e.job,e.stage)
        if job and e.state!="Dismissed":
            event(db,e.job,"Follow-up · "+e.state+(" · "+due if due else ""))
    return {"saved":True}


@router.delete("/{idx}")
def remove(mode:Mode,idx:int,revision:int):
    with connect(mode) as db:
        if not db.execute("DELETE FROM followups WHERE id=? AND revision=?",(idx,revision)).rowcount:
            raise ValueError("Refresh the list first.")
    return {"removed":True}
