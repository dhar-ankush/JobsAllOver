"""Local application reminders are separate from imported email and user-entered tasks."""
from datetime import datetime,timedelta
from hashlib import sha256
from . import storage


def schedule(db,row,cfg):
    if not cfg.reminders or row["status"]!="Applied" or not row["applied"]:
        return 0
    idx=row["id"]
    if db.execute("SELECT 1 FROM reminder_log WHERE job=?",(idx,)).fetchone():
        return 0
    if db.execute("""SELECT 1 FROM followups WHERE job=? AND state IN ('Review','Planned')
                    AND (state='Planned' OR due!='' OR kind IN ('Interview','Assessment','Offer','Decision'))""",(idx,)).fetchone():
        return 0
    due=datetime.fromisoformat(row["applied"]).astimezone().date()+timedelta(days=cfg.follow_days)
    key=sha256(f"automatic:{idx}:{row['applied']}".encode()).hexdigest()
    subject="Check for a reply from "+storage.model(row).company
    db.execute("""INSERT INTO followups(fingerprint,source,subject,sender,kind,due,job,state)
                  VALUES(?, 'Automatic', ?, '', 'Follow-up', ?, ?, 'Planned')""",(key,subject,due.isoformat(),idx))
    db.execute("INSERT INTO reminder_log VALUES(?)",(idx,))
    return 1


def changed(db,idx,status):
    if status=="Applied":
        schedule(db,storage.row_for(db,idx),storage.settings(db))
    else:
        # Preserve user revisions, including snoozed items, imported mail, and manual reminders.
        db.execute("""UPDATE followups SET state='Dismissed',revision=revision+1
                    WHERE job=? AND source='Automatic' AND revision=1 AND state='Planned'""",(idx,))


def backfill(mode):
    with storage.connect(mode) as db:
        db.execute("BEGIN IMMEDIATE")
        cfg=storage.settings(db)
        return sum(schedule(db,row,cfg) for row in db.execute(
            "SELECT * FROM jobs WHERE status='Applied' AND applied IS NOT NULL"))
