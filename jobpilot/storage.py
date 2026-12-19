"""One local database per workspace. Incoming listings never overwrite user work."""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3

from .domain import Profile, Job, Settings, analyse, answers, draft, STATES

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "examples"


def home():
    return Path(os.getenv("JOBPILOT_HOME", str(ROOT / "private"))).expanduser().resolve()


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def setting(db, key, default=None):
    row = db.execute("SELECT data FROM settings WHERE key=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def save(db, key, value):
    db.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(value)))


def profile(db):
    return Profile.model_validate(setting(db, "profile"))


def settings(db):
    return Settings.model_validate(setting(db, "sources", {}))


@contextmanager
def connect(mode):
    if mode not in ("demo", "live"):
        raise ValueError("Unknown workspace.")
    home().mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(home() / (mode + ".sqlite3"), timeout=12)
    db.row_factory = sqlite3.Row
    try:
        db.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS jobs(
            id INTEGER PRIMARY KEY, url TEXT UNIQUE NOT NULL, data TEXT NOT NULL, source TEXT NOT NULL,
            status TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL, letter TEXT DEFAULT '',
            notes TEXT DEFAULT '', response TEXT DEFAULT '{}', applied TEXT);
        CREATE TABLE IF NOT EXISTS history(
            id INTEGER PRIMARY KEY, job INTEGER REFERENCES jobs(id), action TEXT, stamp TEXT);
        CREATE TABLE IF NOT EXISTS listings(
            job INTEGER PRIMARY KEY REFERENCES jobs(id), board TEXT NOT NULL, external_id TEXT NOT NULL,
            seen TEXT NOT NULL, misses INTEGER NOT NULL DEFAULT 0, changed INTEGER NOT NULL DEFAULT 0);
        CREATE INDEX IF NOT EXISTS board_idx ON listings(board);
        CREATE TABLE IF NOT EXISTS packets(
            job INTEGER PRIMARY KEY REFERENCES jobs(id), position INTEGER, signature TEXT NOT NULL,
            made TEXT NOT NULL, content BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS imports(fingerprint TEXT PRIMARY KEY,stamp TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS reminder_log(job INTEGER PRIMARY KEY REFERENCES jobs(id));
        CREATE INDEX IF NOT EXISTS job_history_idx ON history(job, id);
        CREATE TABLE IF NOT EXISTS followups(
            id INTEGER PRIMARY KEY AUTOINCREMENT, fingerprint TEXT UNIQUE, source TEXT, subject TEXT,
            sender TEXT, kind TEXT, due TEXT, job INTEGER REFERENCES jobs(id), state TEXT DEFAULT 'Review',
            revision INTEGER DEFAULT 1);
        CREATE TABLE IF NOT EXISTS stories(
            id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,body TEXT NOT NULL,tags TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS approved_answers(
            id INTEGER PRIMARY KEY AUTOINCREMENT,question_key TEXT NOT NULL,question TEXT NOT NULL,
            answer TEXT NOT NULL,scope TEXT NOT NULL,company TEXT NOT NULL,fingerprint TEXT NOT NULL,
            stamp TEXT NOT NULL,UNIQUE(question_key,scope));
        CREATE TABLE IF NOT EXISTS preparation(
            job INTEGER PRIMARY KEY REFERENCES jobs(id),data TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS distinct_jobs(job INTEGER PRIMARY KEY REFERENCES jobs(id));
        """)
        if setting(db, "profile") is None:
            db.execute("BEGIN IMMEDIATE")
            if setting(db, "profile") is None:
                seed = (SAMPLES if mode == "demo" else home()) / "profile.json"
                p = Profile.model_validate_json(seed.read_text(encoding="utf-8")) if seed.exists() else Profile()
                save(db, "profile", p.model_dump())
                if mode == "demo":
                    for value in json.loads((SAMPLES / "jobs.json").read_text(encoding="utf-8")):
                        status = value.pop("status", "Inbox")
                        idx = add(db, Job(**value), "Sample")
                        if status != "Inbox":
                            transition(db, idx, status, automate=False)
                else:
                    save(db, "sources", Settings(feeds=[dict(kind="Greenhouse", token="parloa", company="Parloa"),
                                                         dict(kind="Greenhouse", token="solarisbank", company="Solaris"),
                                                         dict(kind="Ashby", token="GetYourGuide", company="GetYourGuide"),
                                                         dict(kind="SmartRecruiters", token="scalablegmbh", company="Scalable GmbH")]).model_dump())
            db.commit()
        yield db
        db.commit()
    finally:
        db.close()


def event(db, idx, action):
    db.execute("INSERT INTO history(job,action,stamp) VALUES (?,?,?)", (idx, action, now()))
    db.execute("UPDATE jobs SET updated=? WHERE id=?", (now(), idx))


def add(db, job, source="Manual"):
    cur = db.execute("INSERT OR IGNORE INTO jobs(url,data,source,status,created,updated) VALUES(?,?,?,?,?,?)",
                     (job.url, job.model_dump_json(), source, "Inbox", now(), now()))
    if not cur.rowcount:
        return None
    event(db, cur.lastrowid, "Added from " + source)
    return cur.lastrowid


def row_for(db, idx):
    r = db.execute("SELECT * FROM jobs WHERE id=?", (idx,)).fetchone()
    if r is None:
        raise ValueError("Job no longer exists. Refresh the page.")
    return r


def model(r):
    return Job.model_validate_json(r["data"])


def update_job(db, idx, job):
    current = row_for(db, idx)
    if current["url"] != job.url:
        raise ValueError("A different job link needs a new entry.")
    db.execute("UPDATE jobs SET data=? WHERE id=?", (job.model_dump_json(), idx))
    event(db, idx, "Edited listing. Review any saved drafts.")


def transition(db, idx, status, automate=True):
    if status not in STATES:
        raise ValueError("Unknown status.")
    row = row_for(db, idx)
    if status == row["status"]:
        return
    db.execute("UPDATE jobs SET status=?, applied=COALESCE(applied,?) WHERE id=?",
               (status, now() if status in ("Applied", "Interview", "Offer") else None, idx))
    event(db, idx, f"{row['status']} → {status}")
    if automate:
        from . import remind
        remind.changed(db,idx,status)


def summary(row, p, full=False):
    job = model(row)
    info = analyse(job, p)
    out = {k:row[k] for k in ("id", "source", "status", "created", "updated", "applied")}
    out.update(job.model_dump(exclude=set() if full else {"description", "questions"}))
    out.update(info)
    if full:
        suggested = answers(job, p)
        existing = json.loads(row["response"])
        out.update(letter=row["letter"] or draft(job, p, info), custom=bool(row["letter"]),
                   notes=row["notes"], answers={q:existing.get(q, v) for q, v in suggested.items()})
    return out


def detail(db, idx):
    from .career import enhance
    row=row_for(db,idx)
    p=profile(db)
    out=enhance(db,row,p,summary(row,p,True))
    out["history"] = [dict(row) for row in db.execute(
        "SELECT action,stamp FROM history WHERE job=? ORDER BY id DESC", (idx,))]
    return out
