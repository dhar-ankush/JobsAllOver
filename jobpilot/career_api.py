"""Career library, private interview notes, opt-in research and resume variants."""
from io import BytesIO
import os
from typing import Literal
from zipfile import ZipFile, ZIP_DEFLATED
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import Field
from . import career, documents, research, queue
from .domain import Model, Job
from .storage import connect, profile, row_for, model, event, detail, now

router=APIRouter()
Mode=Literal["demo","live"]


def catalog():
    return [{"id":k,"name":v["name"]} for k,v in career.TRACKS.items()]


@router.get("/api/{mode}/library")
def library(mode:Mode,q:str=""):
    with connect(mode) as db:
        p=profile(db)
        choices=[]
        for item in catalog():
            dummy=Job(company="Preview",url="https://example.invalid/job",title=item["name"])
            view=career.track_view(dummy,p,{},item["id"])
            choices.append({**item,"focus":view["focus"],"summary":view["summary"],"highlights":view["highlights"][:2]})
        return {"records":career.find_records(career.records(db,p),q[:200]),
                "approved":career.approved(db,p),"trends":career.trends(queue.ranked(db)),
                "variants":choices}


@router.get("/api/{mode}/variants.zip")
def variants(mode:Mode):
    with connect(mode) as db:
        p=profile(db)
    if not p.verified:
        raise ValueError("Confirm your profile before exporting.")
    output=BytesIO()
    with ZipFile(output,"w",compression=ZIP_DEFLATED) as archive:
        for key,item in career.TRACKS.items():
            target=Job(company="Preview",url="https://example.invalid/job",title=item["name"])
            view=career.track_view(target,p,{},key)
            for ext in ("pdf","docx"):
                archive.writestr(key+"/Resume_"+key+"."+ext,
                                 documents.render(p,{"variant":view,"matched":[]}, "resume",ext))
    return Response(output.getvalue(),media_type="application/zip",
                    headers={"Content-Disposition":'attachment; filename="JobPilot-Resume-Variants.zip"'})


class Track(Model):
    key: str


@router.put("/api/{mode}/jobs/{idx}/variant")
def set_track(mode:Mode,idx:int,data:Track):
    if data.key!="auto" and data.key not in career.TRACKS:
        raise ValueError("Choose a listed role.")
    with connect(mode) as db:
        db.execute("BEGIN IMMEDIATE")
        row_for(db,idx)
        settings=career.support(db,idx)
        settings["track"]=data.key
        career.put_support(db,idx,settings)
        event(db,idx,"Résumé focus changed · "+data.key)
        return detail(db,idx)


class Story(Model):
    title:str=Field(min_length=1,max_length=150)
    body:str=Field(min_length=5,max_length=2400)
    tags:str=Field(default="",max_length=300)


@router.post("/api/{mode}/stories")
def create_story(mode:Mode,story:Story):
    with connect(mode) as db:
        cur=db.execute("INSERT INTO stories(title,body,tags) VALUES(?,?,?)",(story.title,story.body,story.tags))
        db.execute("DELETE FROM packets")
        return {"id":cur.lastrowid}


@router.put("/api/{mode}/stories/{idx}")
def update_story(mode:Mode,idx:int,story:Story):
    with connect(mode) as db:
        cur=db.execute("UPDATE stories SET title=?,body=?,tags=? WHERE id=?",(story.title,story.body,story.tags,idx))
        if not cur.rowcount:
            raise ValueError("Story not found.")
        db.execute("DELETE FROM packets")
        return {"saved":True}


@router.delete("/api/{mode}/stories/{idx}")
def remove_story(mode:Mode,idx:int):
    with connect(mode) as db:
        db.execute("DELETE FROM stories WHERE id=?",(idx,))
        db.execute("DELETE FROM packets")
        return {"removed":True}


class Approval(Model):
    question:str=Field(min_length=8,max_length=1000)
    answer:str=Field(min_length=1,max_length=4000)
    across:bool=False
    confirmed:bool=False


def save_approval(db,p,company,data):
    if not p.verified or not data.confirmed or not career.reusable(data.question):
        raise ValueError("Approve a general experience answer after verifying your profile.")
    if company.casefold()=="confirm employer":
        raise ValueError("Confirm the employer before saving reusable answers.")
    if data.across and not career.eligible_across(company,data.question,data.answer):
        raise ValueError("This mentions a specific employer or role. Save for this employer only.")
    scope="*" if data.across else career.brand(company)
    db.execute("""INSERT INTO approved_answers(question_key,question,answer,scope,company,fingerprint,stamp)
                 VALUES(?,?,?,?,?,?,?) ON CONFLICT(question_key,scope) DO UPDATE SET
                 question=excluded.question,answer=excluded.answer,company=excluded.company,
                 fingerprint=excluded.fingerprint,stamp=excluded.stamp""",
               (career.question_key(data.question),data.question,data.answer,scope,company,career.profile_id(p),now()))
    db.execute("DELETE FROM packets")


@router.post("/api/{mode}/jobs/{idx}/approve")
def approve(mode:Mode,idx:int,data:Approval):
    with connect(mode) as db:
        db.execute("BEGIN IMMEDIATE")
        job=model(row_for(db,idx))
        if data.question not in career.question_list(job):
            raise ValueError("Choose a saved employer question.")
        save_approval(db,profile(db),job.company,data)
        event(db,idx,"Approved a screening answer for reuse")
        return {"saved":True}


@router.put("/api/{mode}/approved/{idx}")
def reapprove(mode:Mode,idx:int,data:Approval):
    with connect(mode) as db:
        db.execute("BEGIN IMMEDIATE")
        row=db.execute("SELECT * FROM approved_answers WHERE id=?",(idx,)).fetchone()
        if not row or data.question!=row["question"] or data.across!=(row["scope"]=="*"):
            raise ValueError("The saved question or scope has changed. Refresh the library.")
        save_approval(db,profile(db),row["company"],data)
    return {"saved":True}


@router.delete("/api/{mode}/approved/{idx}")
def revoke(mode:Mode,idx:int):
    with connect(mode) as db:
        db.execute("DELETE FROM approved_answers WHERE id=?",(idx,))
        db.execute("DELETE FROM packets")
    return {"removed":True}


class Notes(Model):
    text:str=Field(default="",max_length=3000)
    url:str=Field(default="",max_length=1700)


@router.put("/api/{mode}/jobs/{idx}/company")
def company_notes(mode:Mode,idx:int,data:Notes):
    url=research.reference(data.url) if data.url else ""
    with connect(mode) as db:
        db.execute("BEGIN IMMEDIATE")
        j=model(row_for(db,idx))
        fields=career.support(db,idx)
        fields["own"]=dict(employer=career.brand(j.company),text=data.text,url=url,stamp=now()) if data.text or url else {}
        career.put_support(db,idx,fields)
        event(db,idx,"Updated private company notes")
    return {"saved":True}


class Generate(Model):
    version:str=""
    confirmed:bool=False
    company:str
    title:str


@router.post("/api/live/jobs/{idx}/study/{kind}")
def generate(idx:int,kind:Literal["research","interview"],request:Generate):
    key,name=os.getenv("OPENAI_API_KEY"),os.getenv("JOBPILOT_MODEL")
    if not (request.confirmed and key and name):
        raise ValueError("Configure the API key and model and approve this request.")
    with connect("live") as db:
        j=model(row_for(db,idx))
        p=profile(db)
        info=detail(db,idx)
    if request.company!=j.company or request.title!=j.title or j.company.casefold()=="confirm employer":
        raise ValueError("Confirm the employer and role and refresh before continuing.")
    if kind=="interview" and not p.verified:
        raise ValueError("Confirm your professional profile first.")
    token=career.context_id(j,p,info["variant"])
    if request.version and (request.version!=token or (kind=="interview" and info["interview"])
                            or (kind=="research" and info["company_info"]["web"])):
        raise ValueError("This review changed. Check the current role and saved results.")
    try:
        result=(research.company_brief(j.company,key,name) if kind=="research" else
                research.interview(j,p,info,key,name))
    except Exception:
        raise HTTPException(502,"No usable response. Check model support and network access. Your saved material is unchanged.") from None
    with connect("live") as db:
        db.execute("BEGIN IMMEDIATE")
        latest=model(row_for(db,idx))
        if token!=career.context_id(latest,profile(db),detail(db,idx)["variant"]):
            raise ValueError("The profile or role changed. Result discarded.")
        fields=career.support(db,idx)
        fields[kind]=result
        career.put_support(db,idx,fields)
        event(db,idx,"Saved company research" if kind=="research" else "Saved four AI practice questions")
    return {"saved":True}


@router.delete("/api/{mode}/jobs/{idx}/study/{kind}")
def clear_generated(mode:Mode,idx:int,kind:Literal["research","interview"]):
    with connect(mode) as db:
        db.execute("BEGIN IMMEDIATE")
        row_for(db,idx)
        fields=career.support(db,idx)
        fields.pop(kind,None)
        career.put_support(db,idx,fields)
        event(db,idx,"Cleared "+kind)
    return {"removed":True}
