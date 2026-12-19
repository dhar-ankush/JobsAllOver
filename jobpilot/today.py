"""The daily plan, employer evidence, stage history and local calendar exports."""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from statistics import median
from hashlib import sha256
from html import escape
import re

from fastapi import APIRouter, Response
from typing import Literal
from . import career, queue, storage

router=APIRouter(prefix="/api/{mode}")
Mode=Literal["demo","live"]


def outcomes(db,jobs,days=0):
    history=defaultdict(dict)
    for r in db.execute("SELECT job,action,stamp FROM history WHERE action LIKE '% → %' ORDER BY id"):
        match=re.fullmatch(r"(?:Inbox|Shortlisted|Ready|Applied|Interview|Offer|Closed) → (Interview|Offer)",r["action"])
        if match:
            history[r["job"]].setdefault(match[1],r["stamp"])
    channels=defaultdict(Counter)
    employers=defaultdict(Counter)
    total=Counter()
    elapsed=[]
    for j in jobs:
        if not j["applied"]:
            continue
        applied=datetime.fromisoformat(j["applied"])
        if days and applied.astimezone().date()<date.today()-timedelta(days=days-1):
            continue
        reached=history[j["id"]]
        if "Interview" in reached:
            diff=(datetime.fromisoformat(reached["Interview"])-applied).total_seconds()/86400
            if diff>=0:
                elapsed.append(diff)
        for counts in (total,channels[j["channel"]],employers[career.brand(j["company"])]):
            counts.update(applied=1,interviews=int("Interview" in reached or j["status"]=="Interview"),
                          offers=int("Offer" in reached or j["status"]=="Offer"),closed=int(j["status"]=="Closed"))

    def stats(c):
        def rate(n):
            return round(c[n]*100/c["applied"],1) if c["applied"] else None
        return dict(applied=c["applied"],interviews=c["interviews"],offers=c["offers"],closed=c["closed"],
                    interview_rate=rate("interviews"),offer_rate=rate("offers"))
    return dict(**stats(total),days=days,median_days=round(median(elapsed),1) if elapsed else None,
                channels=[dict(name=k,**stats(c)) for k,c in sorted(channels.items())],
                employers={k:stats(c) for k,c in employers.items()})


def employers(db,jobs):
    groups={}
    for j in jobs:
        key=career.brand(j["company"])
        if key=="confirm employer" or j["queue"] in ("Duplicate","Inactive","Outside filters"):
            continue
        rec=groups.setdefault(key,dict(key=key,name=j["company"],roles=[],locations=Counter(),skills=Counter(),
                                      supported=0,relocation=0,process=[],tracked=0))
        if j["queue"] in ("Older","Tracked"):
            rec["tracked"]+=int(bool(j["applied"]))
            continue
        rec["roles"].append(j["id"])
        rec["locations"].update([j["location"]] if j["location"] else [])
        rec["skills"].update(set(j["matched"]+j["gaps"])-set(j["optional"]))
        rec["supported"]+=int(j["mobility"]["level"]=="Explicit")
        rec["relocation"]+=int(j["mobility"]["relocation"]=="Explicit")
        if len(rec["process"])<2:
            job=storage.model(storage.row_for(db,j["id"]))
            for sentence in re.split(r"\n+|(?<=[.?!])\s+",job.description):
                if re.search(r"\b(interview\w*|assessment|recruitment process|hiring process|coding challenge|technical screen|take.home|bewerbungsprozess|vorstellungsgespräch\w*)\b",sentence,re.I):
                    rec["process"].append(dict(id=j["id"],text=sentence[:240]))
                    break
    for rec in groups.values():
        rec["locations"]=[x for x,_ in rec["locations"].most_common(3)]
        rec["skills"]=sorted(rec["skills"].items(),key=lambda x:(-x[1],x[0]))[:6]
    return sorted((g for g in groups.values() if g["roles"] or g["tracked"]),
                  key=lambda g:(-g["supported"],-len(g["roles"]),g["name"]))


def recommend(db,j):
    d=storage.detail(db,j["id"])
    audit=d["audit"]
    pending=[q for q in career.question_list(storage.model(storage.row_for(db,j["id"]))) if not d["answers"].get(q)]
    return dict(id=j["id"],title=j["title"],company=j["company"],url=j["url"],location=j["location"],
                score=j["score"],rank=j["rank"],prepared=j["prepared"],visa=j["mobility"],focus=d["variant"]["name"],
                why=j["preference"]["labels"],gap=audit["missing"] or audit["needs_example"],
                coverage=audit["coverage"],total=audit["total"],backed=audit["backed"],
                example=next((r["example"] for r in audit["items"] if r["example"] and r["tier"]!="Optional"),""),
                prompt=d["practice"][0]["question"],unanswered=len(pending),reason=j["queue_reason"])


def snapshot(db,days=0):
    jobs=queue.ranked(db)
    ymd=date.today().isoformat()
    results=outcomes(db,jobs,days)
    review=[j for j in jobs if j["queue"]=="Review" and j["role"] and j["place"] and not j["missing"]
            and j["score"] is not None and j["matched"] and not j["conflict"]
            and j["mobility"]["level"] not in {"Existing rights","Unavailable","Conflicting"}
            and j["queue_reason"] in j["reasons"]]
    tasks=[dict(r) for r in db.execute("""SELECT id,subject,kind,due,job,state,source FROM followups
        WHERE state IN ('Review','Planned') ORDER BY due='',due,state='Planned',id DESC""")]
    todo=[r for r in tasks if r["due"] and r["due"]<=ymd]
    interview=[j["id"] for j in jobs if j["status"]=="Interview"]
    return dict(stamp=storage.now(),date=ymd,verified=storage.profile(db).verified,stats=results,
                priorities=[recommend(db,j) for j in jobs if j["rank"]],
                review=[recommend(db,j) for j in review[:5]],
                employers=employers(db,jobs),interviews=interview,
                actions=tasks[:10],due=len(todo),pending=sum(t["state"]=="Review" for t in tasks),
                count=len(tasks),screened=len(jobs),decisions=Counter(j["queue"] for j in jobs),
                last=storage.setting(db,"last_workflow",{}),runs=storage.setting(db,"recent_runs",[]))


@router.get("/today")
def today(mode:Mode,days:Literal["0","30","90"]="0"):
    with storage.connect(mode) as db:
        db.execute("BEGIN")
        return snapshot(db,int(days))


def calendar(db,mode):
    """Export confirmed all-day tasks only. Exclude unconfirmed dates and message text."""
    def fold(line):
        part=""
        for c in line:
            if len((part+c).encode())>75:
                yield part
                part=" "
            part+=c
        yield part

    def clean(text):
        return re.sub(r"[\x00-\x1f\x7f]"," ",text).replace("\\","\\\\").replace(";","\\;").replace(",","\\,")

    lines=["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//JobPilot//Local reminders 1.6//EN","CALSCALE:GREGORIAN"]
    stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for row in db.execute("""SELECT f.*,j.data FROM followups f JOIN jobs j ON j.id=f.job
                             WHERE state='Planned' AND due!='' ORDER BY due,f.id"""):
        job=storage.model(row)
        uid=sha256(f"{mode}-{row['fingerprint']}-{row['id']}".encode()).hexdigest()[:32]
        due=date.fromisoformat(row["due"])
        label=clean(f"{row['kind']} · {job.company} · {job.title}")
        lines.extend(["BEGIN:VEVENT",f"UID:{uid}@jobpilot.local",f"DTSTAMP:{stamp}",f"SEQUENCE:{row['revision']}",
                      "DTSTART;VALUE=DATE:"+due.strftime("%Y%m%d"),
                      "SUMMARY:"+label,"TRANSP:TRANSPARENT","END:VEVENT"])
    lines.append("END:VCALENDAR")
    return "".join(s+"\r\n" for line in lines for s in fold(line)).encode()


@router.get("/reminders.ics")
def events(mode:Mode):
    with storage.connect(mode) as db:
        return Response(calendar(db,mode),media_type="text/calendar",
                        headers={"Content-Disposition":'attachment; filename="JobPilot-reminders.ics"'})


def brief(plan,mode):
    """A private script-free report that also works without the dashboard running."""
    def e(x):
        return escape(str(x),quote=True)
    def role(j):
        title=e(j["title"])+" · "+e(j["company"])
        if mode=="live" and j["url"].startswith("https://"):
            title=f'<a rel="noreferrer noopener" href="{e(j["url"])}">{title}</a>'
        v=j["visa"]
        status=("Drafts ready" if j["prepared"] else "Prepare after review") if j["rank"] else j["reason"]
        questions="1 unanswered employer question" if j["unanswered"]==1 else f"{j['unanswered']} unanswered employer questions"
        return f"""<article><div class="tag">{e(status)}</div><h3>{title}</h3>
        <p>{e(j['location'])} &middot; {e(j['score'])}% match &middot; {e(j['focus'])}</p>
        <p><b>Visa evidence {v['strength']}/3</b> &middot; {e(v['level'])} &middot; Relocation {e(v['relocation'])}</p>
        <blockquote>{e(v['evidence'])}</blockquote>
        <p>{e(' · '.join(j['why']))}</p><p>{e(v['action'])}</p>
        <p><b>Résumé</b> &middot; {j['backed']} of {j['total']} core terms appear in project examples. {questions}.</p>
        <details><summary>Practise this role</summary><p>{e(j['prompt'])}</p><p>{e(j['example'])}</p></details></article>"""
    stats=plan["stats"]
    name="Practice · fictional data" if mode=="demo" else "Private · do not upload"
    tasks="".join(f"<li><b>{e(r['due'] or 'Check date')}</b> &nbsp; {e(r['kind'])} · {e(r['state'])}</li>" for r in plan["actions"])
    warnings="".join("<li>"+e(x)+"</li>" for x in plan["last"].get("errors",[]))
    def cards(key):
        return ''.join(role(j) for j in plan[key]) or '<p>No roles in this group. Check the saved filters and source status.</p>'
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';base-uri 'none';form-action 'none'">
<title>JobPilot · Daily brief</title><style>
*{{box-sizing:border-box}}body{{color:#173831;background:#f0f5f2;font:16px/1.55 system-ui,sans-serif;margin:0}}
main{{max-width:860px;margin:auto;padding:26px 16px}}header{{border-radius:18px;background:#103d34;color:white;padding:26px}}
h1,h2,h3,p{{margin:.35em 0}}h1{{letter-spacing:-1px;font-size:34px}}h2{{margin:26px 0 12px}}header p{{color:#c1ebce}}
article,section{{background:white;border:1px solid #d8e4de;padding:20px;border-radius:14px;margin:12px 0;break-inside:avoid;overflow-wrap:anywhere}}
.tag,small{{font-size:12px;letter-spacing:1px;font-weight:700;text-transform:uppercase}}.tag,a,summary{{color:#14624b}}
blockquote{{padding:8px 14px;margin:10px 0;border-left:3px solid #75ad90;background:#edf6ee}}summary{{cursor:pointer}}
footer{{font-size:13px;margin:25px 0}}ul{{padding-left:20px}}li{{margin:6px 0}}@media print{{body{{background:white}}header,header p{{color:black}}}}
</style><main><header><small>JobPilot AI &nbsp; / &nbsp; {name} &nbsp; / &nbsp; {e(plan['date'])}</small>
<h1>Today’s job search</h1><p>{len(plan['priorities'])} shortlisted &nbsp; · &nbsp; {plan['due']} due now &nbsp; · &nbsp; {len(plan['interviews'])} at interview</p></header>
{('<section><b>Check the run</b><ul>'+warnings+'</ul></section>') if warnings else ''}
<h2>Next actions</h2><section>{'<ul>'+tasks+'</ul>' if tasks else 'No open reminders.'}
<p>Check the original dates and messages in Follow-ups. Showing {len(plan['actions'])} of {plan['count']} open items.</p></section>
<h2>Application shortlist</h2>{cards('priorities')}<h2>Verify before applying</h2>{cards('review')}
<h2>Recorded results</h2><section>{stats['applied']} applications · {stats['interviews']} reached interview · {stats['offers']} reached offer</section>
<footer>Snapshot generated {e(plan['stamp'])}. Scores reflect saved evidence only. Verify availability, eligibility and every document with the employer. Submission is manual.</footer></main></html>""".encode()


@router.get("/brief.html")
def download(mode:Mode):
    return Response(brief(today(mode),mode),media_type="text/html",
                    headers={"Content-Disposition":'attachment; filename="JobPilot-Today.html"'})
