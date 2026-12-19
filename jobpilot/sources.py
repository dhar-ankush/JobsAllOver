"""Read-only integrations. No request follows a link taken from an email or a job."""
import base64
import csv
import html
import io
import json
import re
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from urllib.request import Request, HTTPRedirectHandler, build_opener
from urllib.error import HTTPError
from urllib.parse import urlsplit

from .domain import Job, canonical, channel
from .storage import home, connect, settings, add, save, now

MAX_MAIL = 3_000_000


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def read_json(url, body=None, key=None):
    headers = {"User-Agent":"JobPilot-Local/1.6", "Accept":"application/json"}
    if key:
        headers.update({"Authorization":"Bearer " + key, "Content-Type":"application/json"})
    req = Request(url, data=json.dumps(body).encode() if body else None, headers=headers)
    with build_opener(NoRedirect()).open(req, timeout=40 if body else 14) as r:
        data = r.read(24_000_001)
        if len(data) > 24_000_000:
            raise ValueError("Response too large")
        return json.loads(data)


class Extractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.links = []
        self.link = None
        self.ignored = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.ignored += 1
        if tag in ("br", "p", "li", "div", "h2", "tr"):
            self.parts.append("\n")
        if tag == "a":
            self.link = (dict(attrs).get("href") or "", len(self.parts))

    def handle_data(self, data):
        if not self.ignored:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head"):
            self.ignored = max(0, self.ignored - 1)
        if tag == "a" and self.link:
            url, start = self.link
            self.links.append((url, " ".join("".join(self.parts[start:]).split())))
            self.link = None
        if tag in ("li", "p", "div", "h2", "td", "tr"):
            self.parts.append("\n")


def plain(value):
    parser = Extractor()
    parser.feed(html.unescape(value or ""))
    parser.close()
    return "\n".join(" ".join(line.split()) for line in "".join(parser.parts).splitlines() if line.strip())[:39990]


def alerts(data):
    if len(data) > MAX_MAIL:
        raise ValueError("Choose an email smaller than 3 MB.")
    msg = BytesParser(policy=policy.default).parsebytes(data)
    links = []
    for part in msg.walk():
        if part.get_content_disposition() == "attachment" or part.get_content_type() not in ("text/html", "text/plain"):
            continue
        text = part.get_content()
        if part.get_content_type() == "text/html":
            parser = Extractor()
            parser.feed(text)
            links.extend(parser.links)
        else:
            links.extend((x.rstrip(".,)"), "") for x in re.findall(r'https://[^\s<>"]+', text))
    titles = {}
    for href, label in links:
        try:
            url = canonical(href)
            if channel(url) != "LinkedIn":
                continue
        except ValueError:
            continue
        if label.lower() in ("apply","view job","easy apply","view","view jobs","apply now"):
            label = ""
        if not titles.get(url):
            titles[url] = label[:180]
    return [Job(url=url, company="Confirm employer", title=label or "LinkedIn role " + url.rsplit("/", 1)[-1])
            for url, label in titles.items()][:100]


def parse_import(filename, data):
    if filename.lower().endswith(".eml"):
        jobs = alerts(data)
        if not jobs:
            raise ValueError("No direct LinkedIn job links found. Try adding the job link manually.")
        return [(j, "LinkedIn alert") for j in jobs]
    if filename.lower().endswith(".csv"):
        rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig")))
        if not {"url","title","company"}.issubset(rows.fieldnames or []):
            raise ValueError("CSV needs columns url, title and company.")
        jobs = []
        for i, row in enumerate(rows, 2):
            if i > 501:
                raise ValueError("Split the file into batches of up to 500 rows.")
            try:
                jobs.append((Job(**{k:row.get(k) or "" for k in Job.model_fields}), "CSV"))
            except ValueError:
                raise ValueError(f"Check URL, company, title and field lengths on CSV row {i}.") from None
        if not jobs:
            raise ValueError("CSV contains no jobs.")
        return jobs
    raise ValueError("Choose a .csv or .eml file.")


def matches(value, keywords):
    terms = [s.strip().casefold() for s in keywords.split(",") if s.strip()]
    return not terms or any(term in value.casefold() for term in terms)


def board_key(feed):
    return f"{feed.kind}/{feed.token}"


def published(value):
    from datetime import datetime, timezone
    if not value:
        return ""
    if isinstance(value,(int,float)):
        return datetime.fromtimestamp(value / (1000 if value > 1e11 else 1),timezone.utc).isoformat()
    return str(value)


def smart_pages(token):
    """Only the public postings endpoint. A partial inventory cannot expire roles."""
    url=f"https://api.smartrecruiters.com/v1/companies/{token}/postings"
    offset = 0
    for _ in range(30):
        payload=read_json(f"{url}?destination=PUBLIC&limit=100&offset={offset}")
        records=payload["content"]
        if not isinstance(records,list) or int(payload.get("offset",offset)) != offset:
            raise ValueError("Unexpected SmartRecruiters page.")
        yield from records
        offset += len(records)
        if offset >= int(payload["totalFound"]):
            return
        if not records:
            break
    raise ValueError("Incomplete SmartRecruiters inventory.")


def smart_description(item):
    ad = item.get("jobAd") or {}
    sections = ad.get("sections",ad)
    result=[]
    for key in ("jobDescription","qualifications","additionalInformation","companyDescription"):
        value=sections.get(key) or ""
        result.append(plain(value.get("text","") if isinstance(value,dict) else value))
    return "\n".join(x for x in result if x)[:39990]


def inventory(feed, cfg):
    """Return matching jobs and a complete set of visible addresses before filters."""
    token=feed.token
    kind=feed.kind
    if kind=="Greenhouse":
        data=read_json(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true")["jobs"]
    elif kind=="Ashby":
        data=read_json(f"https://api.ashbyhq.com/posting-api/job-board/{token}?includeCompensation=true")["jobs"]
    elif kind=="SmartRecruiters":
        data=smart_pages(token)
    else:
        api = "api.eu.lever.co" if kind=="Lever EU" else "api.lever.co"
        data=read_json(f"https://{api}/v0/postings/{token}?mode=json")
    if kind!="SmartRecruiters" and not isinstance(data,list):
        raise ValueError("Unexpected board result.")
    found,seen,invalid=[],set(),0
    detail_budget=30
    for item in data:
        try:
            ident=str(item.get("id") or "")
            if kind=="Greenhouse":
                title,url=item["title"],item["absolute_url"]
                location=(item.get("location") or {}).get("name") or ""
                date=item.get("first_published")
                body=plain(item.get("content"))
            elif kind=="Ashby":
                if item.get("isListed") is False:
                    continue
                title,url=item["title"],item["jobUrl"]
                locations=[item.get("location","")]+[j.get("location","") for j in item.get("secondaryLocations") or []]
                location=" / ".join(dict.fromkeys(x for x in locations if x))[:210]
                body=item.get("descriptionPlain") or plain(item.get("descriptionHtml"))
                pay=(item.get("compensation") or {}).get("compensationTierSummary") or ""
                if pay:
                    body += "\nCompensation · " + pay
                date=item.get("publishedAt")
            elif kind=="SmartRecruiters":
                if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",ident):
                    raise ValueError("Missing posting ID.")
                loc=item.get("location") or {}
                country=loc.get("country") or ""
                location=", ".join(x for x in [loc.get("city"),loc.get("region"),"Germany" if country.lower()=="de" else country] if x)
                title=item["name"]
                url=item.get("postingUrl") or item.get("jobAdUrl") or f"https://jobs.smartrecruiters.com/{token}/{ident}"
                date=item.get("releasedDate") or item.get("postedDate")
                body=smart_description(item)
            else:
                title,url=item["text"],item["hostedUrl"]
                location=(item.get("categories") or {}).get("location") or ""
                date=item.get("createdAt")
                body=plain("\n".join([item.get("description") or item.get("descriptionPlain") or "",
                            *[v.get("content","") for v in item.get("lists") or []],item.get("additional") or ""]))
            address=canonical(url)
            seen.add(address)
            if not matches(title,cfg.titles) or not matches(location,cfg.locations):
                continue
            if kind=="SmartRecruiters" and not body:
                if not detail_budget:
                    invalid+=1
                    continue
                detail_budget-=1
                try:
                    record=read_json(f"https://api.smartrecruiters.com/v1/companies/{token}/postings/{ident}")
                    body=smart_description(record)
                    date=date or record.get("releasedDate") or record.get("postedDate")
                    address=canonical(record.get("postingUrl") or record.get("jobAdUrl") or url)
                    seen.add(address)
                except Exception:
                    invalid+=1
                    continue
            job=Job(title=title,url=address,company=feed.company,location=location,
                    published=published(date),description=body[:39990])
            found.append((job,ident))
        except (ValueError,TypeError,KeyError,AttributeError,OverflowError,OSError):
            invalid+=1
    return found,seen,invalid


def board(feed,cfg):
    items,_,skipped=inventory(feed,cfg)
    return [j for j,_ in items],skipped


def public_questions(token, ident):
    """Collect ordinary application labels only. Do not import demographic or consent fields."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",token) or not re.fullmatch(r"[0-9]{1,30}",ident):
        raise ValueError("Invalid Greenhouse job reference.")
    listing=read_json(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs/{ident}?questions=true")
    labels=[]
    for q in listing.get("questions") or []:
        fields=q.get("fields") or []
        if any(f.get("type") in ("input_file","multi_value_multi_select") or
               f.get("name") in ("first_name","last_name","email","phone","resume","cover_letter","resume_text","cover_letter_text") for f in fields):
            continue
        label=" ".join(plain(q.get("label","")).split())
        if not label or re.search(r"\b(consent|disabilit\w*|gender|race|ethnic\w*|veteran|privacy|religion|sexual orientation|demographic\w*|geschlecht|datenschutz|einwilligung)\b",label,re.I):
            continue
        if len(label)<=500 and label not in labels:
            labels.append(label)
    return labels[:40]


def gmail_service(allow_login=False):
    from google.auth.transport.requests import Request as Refresh
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    scopes = ["https://www.googleapis.com/auth/gmail.readonly"]
    path = home() / "token.json"
    creds = Credentials.from_authorized_user_file(str(path), scopes) if path.exists() else None
    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Refresh())
    if not creds or not creds.valid:
        if not allow_login:
            raise ValueError("Run the Gmail setup first.")
        flow = InstalledAppFlow.from_client_secrets_file(str(home() / "credentials.json"), scopes)
        creds = flow.run_local_server(host="127.0.0.1", port=0)
    path.write_text(creds.to_json(), encoding="utf-8")
    path.chmod(0o600)
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def gmail_jobs():
    messages = gmail_service().users().messages()
    result = messages.list(userId="me", q="{from:jobs-noreply@linkedin.com from:jobalerts-noreply@linkedin.com} newer_than:10d", maxResults=50).execute()
    jobs, skipped = [], 0
    for item in result.get("messages", []):
        try:
            raw = messages.get(userId="me", id=item["id"], format="raw").execute()["raw"]
            found = alerts(base64.urlsafe_b64decode(raw + "==="))
            jobs.extend(found)
            skipped += int(not found)
        except Exception:
            skipped += 1
    return jobs, skipped


def update_listing(db, feed, job, ident, stamp):
    """Keep user edits. A conflicting new description requires another review."""
    from .storage import model
    idx=add(db,job,feed.kind+" / "+feed.company)
    stored=db.execute("SELECT * FROM jobs WHERE url=?",(job.url,)).fetchone()
    old=model(stored)
    changed=False
    if not idx:
        old_base=old.model_dump(exclude={"published","questions"})
        new_base=job.model_dump(exclude={"published","questions"})
        changed=old_base!=new_base
        edited=db.execute("SELECT 1 FROM history WHERE job=? AND action LIKE 'Edited listing%' LIMIT 1",(stored['id'],)).fetchone()
        safe=not (edited or stored["applied"] or stored["letter"] or stored["response"]!="{}" or stored["status"]=="Closed")
        if safe and (changed or (job.published and job.published!=old.published)):
            revised=job.model_copy(update={"questions":old.questions,"published":job.published or old.published})
            db.execute("UPDATE jobs SET data=?,updated=? WHERE id=?",(revised.model_dump_json(),stamp,stored["id"]))
            changed=False
    db.execute("""INSERT OR REPLACE INTO listings(job,board,external_id,seen,misses,changed)
                  VALUES (?,?,?,?,0,?)""",(stored["id"],board_key(feed),ident,stamp,int(changed)))
    return bool(idx)


def sync():
    with connect("live") as db:
        cfg=settings(db)
    report={"added":0,"duplicates":0,"skipped":0,"errors":[],"stamp":now(),"boards":[],"missing":0}
    for feed in [*cfg.feeds,*([None] if cfg.gmail else [])]:
        src=feed.kind+" / "+feed.company if feed else "Gmail"
        try:
            if feed:
                items,seen,skipped=inventory(feed,cfg)
            else:
                jobs,skipped=gmail_jobs()
                items=[(j,"") for j in jobs]
            fresh=0
            missing=0
            with connect("live") as db:
                db.execute("BEGIN IMMEDIATE")
                for job,ident in items:
                    fresh+=int(update_listing(db,feed,job,ident,report["stamp"]) if feed else bool(add(db,job,src)))
                if feed and not skipped:
                    tracked=db.execute("""SELECT job,url,misses FROM listings JOIN jobs ON listings.job=jobs.id
                                         WHERE board=?""",(board_key(feed),)).fetchall()
                    for row in tracked:
                        misses=0 if row["url"] in seen else min(2,row["misses"]+1)
                        if misses!=row["misses"]:
                            db.execute("UPDATE listings SET misses=? WHERE job=?",(misses,row["job"]))
                        missing+=int(misses>=2)
            report["added"]+=fresh
            report["duplicates"]+=len(items)-fresh
            report["skipped"]+=skipped
            report["missing"]+=missing
            report["boards"].append({"source":src,"matches":len(items),"new":fresh,"skipped":skipped})
        except Exception as exc:
            code=f"HTTP {exc.code}" if isinstance(exc,HTTPError) else type(exc).__name__
            report["errors"].append(f"{src} ({code}). Check connection and "+("board token." if feed else "Gmail setup."))
    with connect("live") as db:
        save(db,"last",report)
    return report
