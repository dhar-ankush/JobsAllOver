"""Approval boundary for one posting, one page and one set of fields."""
from dataclasses import dataclass,field
import secrets
import threading
import time
from typing import Literal
from fastapi import APIRouter
from pydantic import Field, StrictInt, StrictBool
from . import assist, career, formplan, queue
from .domain import Model, assist_url
from .storage import connect, profile, detail, event, model, row_for, now

router=APIRouter()
Mode=Literal["demo","live"]
REVIEW_SECONDS=300
PRACTICE="Practice form on this computer"


class Start(Model):
    confirmed:StrictBool=False
    destination:str=Field(default="",max_length=2500)


class Reference(Model):
    session:str=Field(min_length=16,max_length=100)


class Scan(Reference):
    controls:list[formplan.Control]|None=Field(default=None,max_length=120)
    step:int=Field(default=1,ge=1,le=3)


class Approval(Reference):
    revision:str=Field(min_length=16,max_length=100)
    selected:list[StrictInt]=Field(min_length=1,max_length=120)
    documents:list[StrictInt]=Field(default_factory=list,max_length=2)
    confirmed:StrictBool=False


@dataclass
class Snapshot:
    revision:str
    moment:float
    controls:list
    signature:str


@dataclass
class Session:
    job:int
    target:str
    driver:object=None
    key:str=field(default_factory=lambda:secrets.token_urlsafe(32))
    last:float=field(default_factory=time.monotonic)
    snapshot:Snapshot|None=None
    scans:int=0
    changes:int=0

    def end(self):
        self.snapshot=None
        if self.driver:
            self.driver.close()


_sessions={}
_locks={key:threading.Lock() for key in ("live","demo")}


def finish(mode):
    s=_sessions.pop(mode,None)
    if s:
        s.end()


def existing(mode):
    s=_sessions.get(mode)
    if s and (time.monotonic()-s.last>assist.IDLE_SECONDS or (s.driver and s.driver.finished.is_set())):
        finish(mode)
        return None
    return s


def lookup(mode,idx,key):
    s=existing(mode)
    if not s or s.job!=idx or not secrets.compare_digest(s.key.encode(),key.encode()):
        raise ValueError("This review is closed or expired. Start a new review.")
    s.last=time.monotonic()
    return s


def context(mode,idx,target):
    with connect(mode) as db:
        p=profile(db)
        d=detail(db,idx)
        if not p.verified:
            raise ValueError("Confirm your profile before using form assistance.")
        if mode=="live":
            if not target or assist_url(d["url"])!=target:
                raise ValueError("Open this role manually. Assisted fill is disabled for this destination.")
            if d["applied"] or d["status"]=="Closed":
                raise ValueError("This role is closed or already has an application recorded.")
            item=next(j for j in queue.ranked(db) if j["id"]==idx)
            if item["duplicate_of"] or item["missing"]:
                raise ValueError("Resolve the potential duplicate or unavailable listing before using assistance.")
        return p,d,career.approved(db,p)


@router.post("/api/{mode}/jobs/{idx}/review/start")
def start(mode:Mode,idx:int,data:Start):
    if not data.confirmed:
        raise ValueError("Check permission and the exact application destination first.")
    target=PRACTICE if mode=="demo" else data.destination
    context(mode,idx,target)
    with _locks[mode]:
        previous=existing(mode)
        if previous and mode=="live":
            raise ValueError("Close the previous assisted window before starting a new application.")
        finish(mode)
        driver=assist.launch(target) if mode=="live" else None
        s=Session(idx,target,driver)
        _sessions[mode]=s
        return {"session":s.key,"destination":s.target,"review_seconds":REVIEW_SECONDS}


@router.post("/api/{mode}/jobs/{idx}/review/scan")
def scan(mode:Mode,idx:int,data:Scan):
    with _locks[mode]:
        s=lookup(mode,idx,data.session)
        s.snapshot=None
        if mode=="live":
            if data.controls is not None:
                raise ValueError("Live forms are read from the authorised window only.")
            address,raw=s.driver.send("scan")
            if len(raw)>120:
                raise ValueError("Large form. Please complete this page manually.")
            controls=[formplan.Control.model_validate(item) for item in raw]
        else:
            if data.controls is None:
                raise ValueError("Choose a practice page.")
            address=f"{PRACTICE} · {data.step}/3"
            controls=data.controls
        p,d,approved=context(mode,idx,s.target)
        rows=formplan.review(controls,p,d,approved)
        s.scans+=1
        revision=secrets.token_urlsafe(24)
        s.snapshot=Snapshot(revision,time.monotonic(),controls,formplan.signature(p,d,rows))
        return {"revision":revision,"rows":rows,"address":address,"scan":s.scans,"focus":d["variant"]["name"],
                "changed":s.changes,"expires":REVIEW_SECONDS}


def validate(mode,idx,data):
    s=lookup(mode,idx,data.session)
    snap=s.snapshot
    if not data.confirmed:
        raise ValueError("Review the selected fields before filling.")
    if not snap or not secrets.compare_digest(data.revision.encode(),snap.revision.encode()):
        raise ValueError("Review is stale or already used. Scan this page again.")
    # A token grants one attempt. Never retry a partial write automatically.
    s.snapshot=None
    if time.monotonic()-snap.moment>REVIEW_SECONDS:
        raise ValueError("The five-minute review expired. Scan again.")
    p,d,approved=context(mode,idx,s.target)
    rows=formplan.review(snap.controls,p,d,approved)
    if formplan.signature(p,d,rows)!=snap.signature:
        raise ValueError("The profile, application or approvals changed. Scan again.")
    return s,p,d,rows


@router.post("/api/{mode}/jobs/{idx}/review/questions")
def import_questions(mode:Mode,idx:int,data:Approval):
    """A one-use, local action. No arbitrary values or form writes accepted."""
    with _locks[mode]:
        _,_,d,rows=validate(mode,idx,data)
        allowed={r["index"]:formplan.question_text(r["label"]) for r in rows if r.get("importable")}
        if data.documents or len(set(data.selected))!=len(data.selected) or not set(data.selected)<=set(allowed):
            raise ValueError("Choose only new screening questions from the current scan.")
        questions=[allowed[i] for i in data.selected]
        with connect(mode) as db:
            db.execute("BEGIN IMMEDIATE")
            row=row_for(db,idx)
            j=model(row)
            if j.questions!=d["questions"] or j.company!=d["company"] or j.url!=d["url"] or row["status"]!=d["status"]:
                raise ValueError("Job changed. Scan again before importing.")
            merged="\n".join([s for s in (j.questions,*questions) if s])
            if len(merged)>4000:
                raise ValueError("This job's question list is full. Edit it before importing more.")
            db.execute("UPDATE jobs SET data=?,updated=? WHERE id=?",
                       (j.model_copy(update={"questions":merged}).model_dump_json(),now(),idx))
            db.execute("DELETE FROM packets WHERE job=?",(idx,))
            event(db,idx,f"Added {len(questions)} questions to the local application kit")
        return {"added":len(questions)}


@router.post("/api/{mode}/jobs/{idx}/review/fill")
def fill(mode:Mode,idx:int,data:Approval):
    with _locks[mode]:
        s,p,d,rows=validate(mode,idx,data)
        expected=[r["index"] for r in rows if r["category"]=="document" and r["index"] in data.selected]
        if sorted(expected)!=sorted(data.documents):
            raise ValueError("Each document needs separate approval.")
        writes=formplan.materialize(rows,data.selected,p,d)
        if mode=="demo":
            return {"practice":writes}
        result=s.driver.send("fill",writes)
        if not all(isinstance(result.get(k),list) for k in ("changed","skipped")):
            raise ValueError("Check the employer form manually. No automatic retry.")
        changed,skipped=result["changed"],result["skipped"]
        if sorted(changed+skipped)!=sorted(data.selected):
            raise ValueError("Review the employer form manually. No automatic retry.")
        s.changes+=len(changed)
        with connect("live") as db:
            event(db,idx,f"Form review {s.scans} · {len(changed)} filled · {len(skipped)} skipped · submission remains manual")
        return {"changed":changed,"skipped":skipped}


@router.post("/api/{mode}/jobs/{idx}/review/close")
def close(mode:Mode,idx:int,data:Reference):
    with _locks[mode]:
        s=lookup(mode,idx,data.session)
        finish(mode)
        return {"closed":True,"scans":s.scans,"changes":s.changes}
