"""Bounded, repeatable local intake for downloaded JobPilot CSVs and saved LinkedIn alerts."""
from hashlib import sha256
from pathlib import Path
from . import storage, sources


def add_or_enrich(db, job, origin):
    """Only complete a pristine LinkedIn alert. Do not replace user-entered listings or answers."""
    if storage.add(db,job,origin):
        return "added"
    if origin=="CSV" and job.company.casefold()!="confirm employer" and job.description:
        row=db.execute("SELECT * FROM jobs WHERE url=?",(job.url,)).fetchone()
        old=storage.model(row)
        if (old.company=="Confirm employer" and not old.description and not old.questions
                and not row["applied"] and row["status"]=="Inbox" and not row["letter"] and not row["notes"]
                and row["response"]=="{}" and row["source"] in ("LinkedIn alert","Gmail")
                and not db.execute("SELECT 1 FROM history WHERE job=? AND action LIKE 'Edited listing%'",(row["id"],)).fetchone()
                and not db.execute("SELECT 1 FROM preparation WHERE job=?",(row["id"],)).fetchone()):
            db.execute("UPDATE jobs SET data=? WHERE id=?",(job.model_dump_json(),row["id"]))
            storage.event(db,row["id"],"Completed an untouched alert from a matching CSV link")
            return "enriched"
    return "duplicates"


def ingest(db,items):
    counts={"added":0,"enriched":0,"duplicates":0}
    for job,origin in items:
        counts[add_or_enrich(db,job,origin)]+=1
    return counts


def scan(cfg):
    out=dict(files=0,added=0,enriched=0,duplicates=0,errors=[])
    folders=[]
    if cfg.inbox:
        folders.append((storage.home()/"inbox",False))
    if cfg.download_csv:
        folders.append((Path.home()/"Downloads",True))
    for path,downloads in folders:
        try:
            if not downloads:
                path.mkdir(mode=0o700,parents=True,exist_ok=True)
            if path.is_symlink() or path.resolve()!=path.absolute():
                raise ValueError()
            files=sorted((p for p in path.iterdir() if
                (p.name.casefold().startswith("jobpilot") and p.suffix.lower()==".csv" if downloads
                 else p.suffix.lower() in {".csv",".eml"})),key=lambda p:p.name)
        except (OSError,ValueError,RuntimeError):
            out["errors"].append("Check your Downloads folder." if downloads else "Check the local inbox folder.")
            continue
        for f in files:
            try:
                if f.is_symlink() or not f.is_file() or f.resolve().parent!=path.resolve():
                    continue
                with f.open('rb') as stream:
                    raw=stream.read(sources.MAX_MAIL+1)
                if len(raw)>sources.MAX_MAIL:
                    raise ValueError("File exceeds limit")
                key=sha256(raw).hexdigest()
                with storage.connect("live") as db:
                    if db.execute("SELECT 1 FROM imports WHERE fingerprint=?",(key,)).fetchone():
                        continue
                    items=sources.parse_import(f.name,raw)
                    db.execute("BEGIN IMMEDIATE")
                    if not db.execute("INSERT OR IGNORE INTO imports VALUES(?,?)",(key,storage.now())).rowcount:
                        continue
                    counts=ingest(db,items)
                out["files"]+=1
                for k,n in counts.items():
                    out[k]+=n
            except Exception:
                out["errors"].append(f"Could not import {f.name[:100]}. Check format and the 3 MB limit.")
    return out
