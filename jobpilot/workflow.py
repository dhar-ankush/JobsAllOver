"""One local run for the dashboard and scheduler. No browser, outbound mail or paid API calls."""
from contextlib import contextmanager
from datetime import datetime,timezone
import os
import sqlite3
import tempfile
from . import followups, intake, queue, remind, sources, storage, today


@contextmanager
def exclusive(mode):
    """OS-backed SQLite lock shared by scheduled and dashboard processes, released on crash."""
    root=storage.home()
    root.mkdir(parents=True,exist_ok=True,mode=0o700)
    lock=sqlite3.connect(root/f"{mode}-run.sqlite3",timeout=0)
    try:
        try:
            lock.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError:
            raise ValueError("A daily run is already in progress. Refresh when it finishes.") from None
        yield
    finally:
        lock.close()


def write_file(path,content):
    fd,temp=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as handle:
            handle.write(content)
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def publish(mode,result):
    folder=storage.home()/("practice" if mode=="demo" else "daily")
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    if folder.is_symlink() or folder.resolve()!=folder.absolute():
        raise ValueError("Choose an ordinary output directory.")
    # Fixed names are managed snapshots. Never carry forward a previous short list on an empty run.
    bundle=folder/"JobPilot-Packets.zip"
    if result["prepared"]:
        write_file(bundle,queue.download_batch(mode))
    else:
        bundle.unlink(missing_ok=True)
    with storage.connect(mode) as db:
        db.execute("BEGIN")
        plan=today.snapshot(db)
        plan["last"]=result
        write_file(folder/"JobPilot-Reminders.ics",today.calendar(db,mode))
        write_file(folder/"JobPilot-Today.html",today.brief(plan,mode))


def run(mode="live"):
    if mode not in ("live","demo"):
        raise ValueError("Unknown workspace.")
    with exclusive(mode):
        start=datetime.now(timezone.utc)
        with storage.connect(mode) as db:
            cfg=storage.settings(db)
        errors=[]
        steps=[]
        def step(name,fn,default):
            try:
                value=fn()
            except Exception as exc:
                errors.append(f"{name} failed ({type(exc).__name__}). Check this step and retry.")
                steps.append(dict(name=name,status="Failed"))
                return default
            issues=value.get("errors",[]) if isinstance(value,dict) else []
            errors.extend(issues)
            steps.append(dict(name=name,status="Check" if issues else "Done"))
            return value
        sync=dict(added=0,duplicates=0,skipped=0,boards=[])
        incoming=dict(files=0,added=0,enriched=0,duplicates=0)
        count=0
        if mode=="live":
            if cfg.inbox or cfg.download_csv:
                incoming=step("Import files",lambda:intake.scan(cfg),incoming)
            sync=step("Sync sources",sources.sync,sync)
            if cfg.gh_questions:
                def enrich():
                    n,problems=queue.enrich_questions()
                    return dict(count=n,errors=problems)
                count=step("Screening questions",enrich,{"count":0})["count"]
        mail=None
        if mode=="demo" or cfg.reply_sync:
            def read_mail():
                report=followups.fetch(mode,followups.Permission(confirmed=True))
                if report["skipped"] or report["more"]:
                    report["errors"]=["Some results were skipped or exceeded the 40-message limit. Check the inbox."]
                return report
            mail=step("Sample emails" if mode=="demo" else "Gmail headers",read_mail,None)
        reminders=step("Follow-up reminders",lambda:remind.backfill(mode),0) if cfg.reminders else 0
        result=step("Rank and prepare",lambda:queue.prepare(mode),
                    dict(stamp=storage.now(),selected=0,prepared=0,reused=0,review=0,duplicates=0,verification_needed=True))
        result.update(sync=sync,questions=count,incoming=incoming,mail=mail,reminders=reminders,
                      steps=steps,errors=errors,exported=False)
        if cfg.export_brief:
            def export():
                publish(mode,result)
                return True
            result["exported"]=step("Private files",export,False)
        result["duration"]=round((datetime.now(timezone.utc)-start).total_seconds(),1)
        result["stamp"]=storage.now()
        with storage.connect(mode) as db:
            db.execute("BEGIN IMMEDIATE")
            history=storage.setting(db,"recent_runs",[])
            item=dict(stamp=result["stamp"],new=sync["added"]+incoming["added"],prepared=result["prepared"],
                      replies=mail["added"] if mail else 0,errors=len(errors))
            storage.save(db,"recent_runs",[item,*history[:13]])
            storage.save(db,"last_workflow",result)
            storage.save(db,"last_preparation",result)
        return result
