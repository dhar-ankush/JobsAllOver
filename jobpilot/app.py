import csv
import io
import os
from pathlib import Path
import re
from typing import Literal

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from pydantic import Field

from . import documents, sources, queue, intake
from .matching import WEIGHTS
from .career_api import router as career_router, catalog
from .followups import router as followup_router
from . import workflow, today
from .review import router as review_router
from .domain import Job, Model, Profile, Settings, STATES
from .storage import (connect, home, settings, profile, save, setting, add, detail,
                      row_for, model, event, transition, update_job)

WEB = Path(__file__).parent / "web"
Mode = Literal["demo","live"]
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(career_router)
app.include_router(review_router)
app.include_router(followup_router)
app.include_router(today.router)


@app.middleware("http")
async def local(request: Request, call_next):
    host = request.headers.get("host","")
    origin = request.headers.get("origin")
    if (not re.fullmatch(r"(127\.0\.0\.1|localhost)(:\d{1,5})?", host) or
            (origin and origin != "http://" + host) or
            request.headers.get("sec-fetch-site","") == "cross-site" or
            (request.method not in ("GET","HEAD") and request.headers.get("x-jobpilot") != "local")):
        return JSONResponse({"detail":"Open JobPilot directly on this computer."}, status_code=403)
    if request.method not in ("GET","HEAD"):
        length = request.headers.get("content-length","")
        if not length.isdigit() or len(length)>8 or int(length)>3_100_000:
            return JSONResponse({"detail":"Request too large. Limit files to 3 MB."}, status_code=413)
    response = await call_next(request)
    response.headers.update({
        "Cache-Control":"no-store", "Referrer-Policy":"no-referrer", "X-Frame-Options":"DENY",
        "X-Content-Type-Options":"nosniff",
        "Content-Security-Policy":"default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:"})
    return response


@app.exception_handler(RequestValidationError)
async def invalid(req, exc):
    error = exc.errors()[0]
    return JSONResponse({"detail":f"{error['loc'][-1]} · {error['msg']}"},status_code=422)


@app.exception_handler(ValueError)
async def value_error(req, exc):
    return JSONResponse({"detail":str(exc)[:250]}, status_code=400)


@app.get("/")
def index():
    return FileResponse(WEB / "index.html")


@app.get("/api/{mode}/state")
def state(mode: Mode):
    with connect(mode) as db:
        p = profile(db)
        jobs=queue.ranked(db)
        summaries={}
        if mode=="live" and not p.summaries and p.name:
            seed=home()/"profile.json"
            if seed.exists():
                try:
                    starting=Profile.model_validate_json(seed.read_text(encoding="utf-8"))
                    if starting.name.casefold()==p.name.casefold():
                        summaries=starting.summaries
                except (OSError,ValueError):
                    pass
        pending_actions=db.execute("SELECT COUNT(*) FROM followups WHERE state IN ('Planned','Review') AND due!='' AND due<=date('now','localtime')").fetchone()[0]
        return {"followups_due":pending_actions,"jobs":jobs,"profile":p,"suggested_summaries":summaries,"sources":settings(db),"last":setting(db,"last"),
                "preparation":setting(db,"last_preparation"),"weights":WEIGHTS,
                "states":STATES,"tracks":catalog(),"ai":bool(os.getenv("OPENAI_API_KEY") and os.getenv("JOBPILOT_MODEL")) and mode=="live"}


@app.put("/api/{mode}/profile")
def edit_profile(mode: Mode, p: Profile):
    with connect(mode) as db:
        if profile(db)!=p:
            db.execute("DELETE FROM packets")
        save(db, "profile", p.model_dump())
    return {"saved":True}


@app.put("/api/live/sources")
def configure(cfg: Settings):
    with connect("live") as db:
        save(db, "sources", cfg.model_dump())
    return {"saved":True}


@app.post("/api/live/sync")
def run_sync():
    return sources.sync()


@app.post("/api/{mode}/workflow")
def workflow_run(mode:Mode):
    return workflow.run(mode)


@app.post("/api/live/daily")
def run_daily():
    return queue.daily()


@app.post("/api/{mode}/prepare")
def prepare(mode: Mode):
    return queue.prepare(mode)


@app.get("/api/{mode}/daily.zip")
def daily_zip(mode: Mode):
    return Response(queue.download_batch(mode),media_type="application/zip",
                    headers={"Content-Disposition":f'attachment; filename="JobPilot-{mode}-drafts.zip"'})


class Distinct(Model):
    distinct: bool


@app.put("/api/{mode}/jobs/{idx}/distinct")
def distinct(mode:Mode,idx:int,data:Distinct):
    with connect(mode) as db:
        row_for(db,idx)
        if data.distinct:
            db.execute("INSERT OR IGNORE INTO distinct_jobs(job) VALUES (?)",(idx,))
        else:
            db.execute("DELETE FROM distinct_jobs WHERE job=?",(idx,))
        event(db,idx,"Separate opening confirmed" if data.distinct else "Restored duplicate checks")
        return {"distinct":data.distinct}


@app.post("/api/{mode}/import")
async def upload(request: Request, mode: Mode, filename: str):
    jobs = sources.parse_import(filename, await request.body())
    with connect(mode) as db:
        db.execute("BEGIN IMMEDIATE")
        result=intake.ingest(db,jobs)
        return {k:v for k,v in result.items() if k!="enriched" or v}


@app.post("/api/{mode}/jobs")
def create(mode: Mode, job: Job):
    with connect(mode) as db:
        idx = add(db, job)
        if not idx:
            idx = db.execute("SELECT id FROM jobs WHERE url=?", (job.url,)).fetchone()[0]
            return {"id":idx, "duplicate":True}
        return {"id":idx, "duplicate":False}


@app.get("/api/{mode}/jobs/{idx}")
def get(mode: Mode, idx: int):
    with connect(mode) as db:
        return detail(db, idx)


@app.put("/api/{mode}/jobs/{idx}")
def edit(mode: Mode, idx: int, job: Job):
    with connect(mode) as db:
        update_job(db,idx,job)
        return detail(db,idx)


class Progress(Model):
    status: str
    confirmed: bool = False


@app.post("/api/{mode}/jobs/{idx}/status")
def progress(mode: Mode, idx:int, data: Progress):
    with connect(mode) as db:
        if data.status in ("Applied","Interview","Offer") and not data.confirmed:
            raise ValueError("Confirm that you applied outside JobPilot first.")
        transition(db,idx,data.status)
        return detail(db, idx)


class Kit(Model):
    letter: str = Field(max_length=8000)
    answers: dict[str,str] = Field(default_factory=dict, max_length=150)
    notes: str = Field(max_length=8000)


@app.post("/api/{mode}/jobs/{idx}/kit")
def kit(mode: Mode, idx:int, data: Kit):
    import json
    with connect(mode) as db:
        current = detail(db,idx)
        if any(q not in current["answers"] or len(v)>4000 for q,v in data.answers.items()):
            raise ValueError("Review answer lengths and refresh the job.")
        existing = json.loads(row_for(db,idx)["response"])
        existing.update(data.answers)
        existing = {k:v for k,v in existing.items() if k in current["answers"]}
        db.execute("UPDATE jobs SET letter=?,response=?,notes=? WHERE id=?",
                   (data.letter,json.dumps(existing),data.notes,idx))
        event(db,idx,"Saved drafts and notes")
        return detail(db,idx)


@app.get("/api/{mode}/jobs/{idx}/document/{kind}.{extension}")
def download(mode: Mode, idx:int, kind: Literal["resume","letter","interview"], extension: Literal["pdf","docx"]):
    with connect(mode) as db:
        info, p = detail(db,idx), profile(db)
    if not p.verified:
        raise ValueError("Confirm the profile before exporting.")
    stem = re.sub("[^a-zA-Z0-9_-]+","_",p.name+"_"+info["company"])[:90]
    if kind=="interview":
        stem="PRIVATE_"+stem
    mime = "application/pdf" if extension=="pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return Response(documents.render(p,info,kind,extension), media_type=mime,
                    headers={"Content-Disposition":f'attachment; filename="{stem}_{kind}.{extension}"'})


@app.get("/api/{mode}/jobs/{idx}/packet.zip")
def packet(mode: Mode, idx: int):
    with connect(mode) as db:
        info, p = detail(db,idx), profile(db)
    if not p.verified:
        raise ValueError("Confirm the profile before exporting.")
    stem = re.sub("[^a-zA-Z0-9_-]+","_",info["company"])[:70]
    return Response(documents.packet(p,info), media_type="application/zip",
                    headers={"Content-Disposition":f'attachment; filename="{stem}_application_{idx}.zip"'})


class Consent(Model):
    confirmed: bool = False


@app.post("/api/live/jobs/{idx}/ai")
def suggest(idx:int, consent: Consent):
    key, name = os.getenv("OPENAI_API_KEY"), os.getenv("JOBPILOT_MODEL")
    if not (consent.confirmed and key and name):
        raise ValueError("Set API credentials and confirm this individual request.")
    with connect("live") as db:
        job, p = model(row_for(db,idx)), profile(db)
    try:
        return {"letter":documents.ai_draft(p,job,key,name)}
    except Exception:
        raise HTTPException(502,"Draft unavailable. Check API key, model access and connection. Your local letter is unchanged.") from None


class AnswerRequest(Model):
    question: str = Field(min_length=1,max_length=1000)
    confirmed: bool = False


@app.post("/api/live/jobs/{idx}/answer")
def answer(idx:int, request: AnswerRequest):
    key, name = os.getenv("OPENAI_API_KEY"), os.getenv("JOBPILOT_MODEL")
    if not (request.confirmed and key and name):
        raise ValueError("Configure the AI service and confirm this request.")
    with connect("live") as db:
        job, p = model(row_for(db,idx)), profile(db)
    q = request.question
    if q not in [line.strip() for line in job.questions.splitlines()] or not p.verified:
        raise ValueError("Confirm your profile and select a saved employer question.")
    if re.search(r"salary|compensation|sponsor|permit|visa|authori[sz]|years|citizen|salary|notice period|relocat|disabil|gender|demographic|consent|ethnic|religio|veteran|legally|eligible|personal data|passport|criminal|race",q,re.I):
        raise ValueError("Use your own reviewed answer for this question.")
    try:
        return documents.question_draft(p,job,q,key,name)
    except Exception:
        raise HTTPException(502,"Draft unavailable. Check model support for structured outputs and API access.") from None


@app.post("/api/demo/jobs/{idx}/receipt")
def sandbox(idx:int, values: dict[str,str]):
    with connect("demo") as db:
        if not values.get("email") or not values.get("first_name"):
            raise ValueError("Complete the practice form first.")
        row_for(db,idx)
        transition(db,idx,"Applied")
        event(db,idx,"Practice receipt recorded locally. No external submission.")
    return {"message":"Practice application recorded in Demo only."}


def csv_cell(value):
    v = "" if value is None else str(value)
    return "'" + v if v.lstrip().startswith(("=","+","-","@")) else v


@app.get("/api/{mode}/tracker.csv")
def tracker(mode: Mode):
    with connect(mode) as db:
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        results={j["id"]:j for j in queue.ranked(db)}
        writer.writerow(["title","company","location","url","status","added_utc","applied_utc","source","notes","description","questions","published","score","decision","reason","duplicate_of","rank","prepared"])
        for r in db.execute("SELECT * FROM jobs ORDER BY id DESC"):
            j = model(r)
            writer.writerow([csv_cell(x) for x in [j.title,j.company,j.location,j.url,r["status"],r["created"],
                                                   r["applied"],r["source"],r["notes"],j.description,j.questions,j.published,
                                                   *[results[r["id"]][k] for k in ("score","queue","queue_reason","duplicate_of","rank","prepared")]]])
    return Response("\ufeff" + stream.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition":'attachment; filename="JobPilot-'+mode+'.csv"'})


app.mount("/static",StaticFiles(directory=WEB),name="static")
