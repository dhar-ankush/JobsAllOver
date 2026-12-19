"""Build a deduplicated review queue without changing any application stage."""
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile
import re
import unicodedata

from . import documents, sources
from .storage import connect, profile, settings, model, setting, save, detail, summary, now, event


def norm(value):
    value=unicodedata.normalize("NFKD",value.casefold())
    value="".join(c for c in value if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9+#]+",value))


def identity(job):
    """A possible match suppresses repeat preparation only. Keep both source records."""
    employer=re.sub(r"\b(?:gmbh|ag|inc|ltd|se|llc|limited)\b","",norm(job.company)).strip()
    title=re.sub(r"\b(?:m w d|m f d|m f x|f m d|w m d|all genders|d m w|m f|m w x)\b","",norm(job.title))
    title=re.sub(r"\bsr\b","senior",title.replace("back end","backend"))
    place=norm(job.location).replace("munchen","munich").replace("koln","cologne")
    city=re.sub(r"\b(?:germany|deutschland|de|remote|hybrid|onsite|on site)\b","",place).strip()
    if not employer or not title or employer=="confirm employer":
        return None
    return " ".join(employer.split())," ".join(title.split())," ".join(city.split())


def signature(p,row):
    return sha256(repr(("1.6",p.model_dump_json(),row["data"],row["letter"],row["response"])).encode()).hexdigest()


def tag_duplicates(entries, distinct):
    groups={}
    def priority(pair):
        j,_=pair
        return (not bool(j["applied"]),j["status"]!="Closed",j["status"] not in ("Ready","Shortlisted"),
                j["queue"]!="Candidate",j["channel"]=="LinkedIn",-(j["score"] or 0),j["id"])
    for j,job in sorted(entries,key=priority):
        j["duplicate_of"]=None
        j["distinct"]=j["id"] in distinct
        key=identity(job)
        if not key or j["distinct"]:
            continue
        employer,title,city=key
        records=groups.setdefault((employer,title),[])
        words=set(norm(job.description).split())
        host=urlsplit(job.url).hostname
        for prev,other_city,prior,domain in records:
            if city and other_city and city!=other_city:
                continue
            similarity=len(words&prior)/max(1,len(words|prior))
            cross=host!=domain and city and city==other_city
            if (cross or (len(words)>8 and similarity>=0.82)) and not j["applied"] and j["status"]!="Closed":
                j["duplicate_of"]=prev["id"]
                j["queue"]="Duplicate"
                j["queue_reason"]=f"Possible repeat of #{prev['id']} · {prev['channel']} · {prev['status']}"
                break
        if not j["duplicate_of"]:
            records.append((j,city,words,host))


def ranked(db, instant=None):
    p=profile(db)
    cfg=settings(db)
    current=instant or datetime.now(timezone.utc)
    rows=db.execute("""SELECT j.*,COALESCE(l.misses,0) misses,COALESCE(l.changed,0) changed,
         l.seen,l.board,k.signature,k.made FROM jobs j LEFT JOIN listings l ON j.id=l.job
         LEFT JOIN packets k ON j.id=k.job ORDER BY j.id DESC""").fetchall()
    distinct={r[0] for r in db.execute("SELECT job FROM distinct_jobs")}
    active_boards={sources.board_key(f) for f in cfg.feeds}
    entries=[]
    for row in rows:
        j=summary(row,p)
        job=model(row)
        age=(current-datetime.fromisoformat(job.published or row["created"])).total_seconds()/3600
        j.update(age_hours=round(age,1),date_source="Published" if job.published else "First seen",
                 missing=row["misses"],last_seen=row["seen"],prepared=False,
                 queue="Candidate",queue_reason="Matches your saved requirements")
        if row["applied"] or row["status"]=="Closed":
            queue,why="Tracked","Previously applied or closed"
        elif row["misses"]>=2:
            queue,why="Inactive","Absent from two complete board scans. Verify availability."
        elif row["misses"]:
            queue,why="Review","Missing from the latest board scan"
        elif row["changed"]:
            queue,why="Review","Employer listing changed. Check the source and update the saved job."
        elif row["board"] and row["board"] not in active_boards:
            queue,why="Review","This board is no longer enabled."
        elif row["board"] and (not sources.matches(job.title,cfg.titles) or not sources.matches(job.location,cfg.locations)):
            queue,why="Outside filters","Outside the saved board filters"
        elif age < -1:
            queue,why="Review","Check the future publication date."
        elif cfg.age_hours and age>cfg.age_hours:
            queue,why="Older",f"Outside the {cfg.age_hours}-hour window"
        elif not job.published and not cfg.first_seen and cfg.age_hours:
            queue,why="Review","No employer publication date"
        elif j["decision"]!="Eligible":
            queue,why=j["decision"],j["reasons"][0]
        elif j["score"] is None or j["score"]<cfg.minimum_score:
            queue,why="Below threshold",f"Score below {cfg.minimum_score}%"
        else:
            queue,why=j["queue"],j["queue_reason"]
        j.update(queue=queue,queue_reason=why)
        j["priority"]=(j["score"] or 0)+(j["preference"]["bonus"] if cfg.use_preferences and j["score"] is not None else 0)
        if row["signature"] and p.verified and row["signature"]==signature(p,row):
            j["prepared"]=True
        entries.append((j,job))
    tag_duplicates(entries,distinct)
    order={"Candidate":0,"Review":1,"Below threshold":2,"Duplicate":3,"Excluded":4,"Older":5,"Tracked":6}
    jobs=sorted([entry[0] for entry in entries],
                key=lambda j:(order.get(j["queue"],7),-j["priority"],-(j["score"] or 0),j["age_hours"],j["id"]))
    count=0
    for j in jobs:
        j["rank"]=None
        if j["queue"]=="Candidate":
            count+=1
            if count<=cfg.daily_limit:
                j["rank"]=count
        if not j["rank"]:
            j["prepared"]=False
    return jobs


def enrich_questions():
    """Read only a short list of questions, only for configured Greenhouse boards."""
    with connect("live") as db:
        cfg=settings(db)
        if not cfg.gh_questions:
            return 0, []
        allowed={sources.board_key(f):f.token for f in cfg.feeds if f.kind=="Greenhouse"}
        selected=[j["id"] for j in ranked(db) if j["rank"]]
        refs=[]
        for idx in selected:
            rec=db.execute("""SELECT l.board,l.external_id,j.data FROM listings l JOIN jobs j
                             ON j.id=l.job WHERE j.id=?""",(idx,)).fetchone()
            if rec and rec["board"] in allowed and rec["external_id"] and not model(rec).questions:
                refs.append((idx,allowed[rec["board"]],rec["external_id"],rec["data"]))
    total,errors=0,[]
    for idx,token,external,old in refs:
        try:
            labels=sources.public_questions(token,external)
            lines=[]
            for label in labels:
                if len("\n".join(lines+[label]))<=4000:
                    lines.append(label)
            if not lines:
                continue
            with connect("live") as db:
                job=model({"data":old}).model_copy(update={"questions":"\n".join(lines)})
                cur=db.execute("""UPDATE jobs SET data=? WHERE id=? AND data=? AND applied IS NULL AND status!='Closed'""",
                               (job.model_dump_json(),idx,old))
                if cur.rowcount:
                    event(db,idx,"Imported public Greenhouse questions for review")
                    total+=len(lines)
        except Exception:
            errors.append(f"Check screening questions on the employer page for job #{idx}.")
    return total,errors


def prepare(mode="live"):
    """Rebuild the latest shortlist atomically and reuse unchanged ZIPs. No network or submissions."""
    with connect(mode) as db:
        db.execute("BEGIN IMMEDIATE")
        jobs=ranked(db)
        p=profile(db)
        report=dict(stamp=now(),selected=0,prepared=0,reused=0,review=0,duplicates=0,errors=[],
                    verification_needed=not p.verified)
        keep=[]
        for j in jobs:
            report["review"]+=int(j["queue"]=="Review")
            report["duplicates"]+=int(j["queue"]=="Duplicate")
            if not j["rank"]:
                continue
            report["selected"]+=1
            if not p.verified:
                continue
            idx=j["id"]
            try:
                if j["prepared"]:
                    db.execute("UPDATE packets SET position=? WHERE job=?",(j["rank"],idx))
                    report["reused"]+=1
                else:
                    row=db.execute("SELECT * FROM jobs WHERE id=?",(idx,)).fetchone()
                    content=documents.packet(p,detail(db,idx))
                    db.execute("INSERT OR REPLACE INTO packets VALUES (?,?,?,?,?)",
                               (idx,j["rank"],signature(p,row),report["stamp"],content))
                    event(db,idx,"Prepared draft packet locally for review")
                keep.append(idx)
            except Exception as exc:
                report["errors"].append(f"Job #{idx} · {type(exc).__name__} creating packet. Review profile and listing.")
        for r in db.execute("SELECT job FROM packets").fetchall():
            if r[0] not in keep:
                db.execute("DELETE FROM packets WHERE job=?", (r[0],))
        report["prepared"]=len(keep)
        save(db,"last_preparation",report)
    return report


def daily():
    from .workflow import run
    return run("live")


def download_batch(mode):
    with connect(mode) as db:
        db.execute("BEGIN")
        jobs=[j for j in ranked(db) if j["prepared"]]
        if not jobs:
            raise ValueError("No current packets. Check your profile and prepare the queue.")
        out=BytesIO()
        lines=["PRIVATE APPLICATION DRAFTS · REVIEW BEFORE USE","Only upload requested documents, never the archive or private notes.",""]
        with ZipFile(out,"w",compression=ZIP_DEFLATED) as archive:
            for j in jobs:
                row=db.execute("SELECT content FROM packets WHERE job=?",(j["id"],)).fetchone()
                name=re.sub("[^a-zA-Z0-9_-]+","_",j["company"])[:60]
                folder=f"{j['rank']:02d}_{name}_{j['id']}"
                with ZipFile(BytesIO(row["content"])) as packet:
                    for file in packet.namelist():
                        archive.writestr(folder+"/"+file,packet.read(file))
                lines.extend((folder+" · "+j["title"],j["url"],j["visa"]+" · "+j["date_source"]+" "+(j["published"] or j["created"]),""))
            archive.writestr("PRIVATE_Index.txt","\r\n".join(lines).encode("utf-8-sig"))
        return out.getvalue()
