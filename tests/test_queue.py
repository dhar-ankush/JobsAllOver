"""Regression cases for JobPilot 1.2. No credentials or external requests."""
from datetime import datetime, timedelta, timezone
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from fastapi.testclient import TestClient
from jobpilot import queue, sources, storage
from jobpilot.app import app
from jobpilot.domain import Job, Profile, Feed, Settings, analyse, canonical
from jobpilot.matching import euro_range

SAMPLE=Path(__file__).resolve().parents[1]/"examples"
PROFILE=Profile.model_validate_json((SAMPLE/"profile.json").read_text(encoding="utf-8"))
BASE={"company":"Sample Bank", "location":"Berlin, Germany","title":"Senior Java Engineer",
      "url":"https://example.invalid/jobs/1","description":"Develop transaction processing services with Java and Kafka. We offer visa sponsorship."}
GREEN=dict(kind="Greenhouse",token="bank",company="Sample Bank")
GH_ITEM=dict(title="Senior Java Engineer",location={"name":"Berlin"},content=BASE["description"],id=812,
             absolute_url="https://job-boards.greenhouse.io/bank/jobs/812")


def evaluate(text, title="Senior Java Engineer",p=PROFILE):
    return analyse(Job(**{**BASE,"title":title,"description":text}),p)


class Ranking(unittest.TestCase):
    def test_ten_cases(self):
        rows=[
            ("Junior Java Developer","Use Java and Spring Boot. You must already have the right to work in Germany. German C1 required.","Excluded"),
            ("Senior Software Engineer","Develop payment services with Java. Kubernetes, Redis, Rust and Terraform are a nice to have. Visa sponsorship available.","Eligible"),
            ("Senior Java Engineer","Use Java and Spring Boot. We offer visa sponsorship. Working language English.","Eligible"),
            ("Senior Java Engineer","Java und Spring Boot, Deutschkenntnisse auf C1-Niveau erforderlich. Wohnsitz in Deutschland erforderlich.","Review"),
            ("Senior Backend Engineer","Build Java and Kafka services. We offer no visa sponsorship for this role.","Excluded"),
            ("Senior Java Engineer","Use Java and Spring Boot. We offer relocation assistance. Working language English.","Review"),
            ("Senior Java Engineer","Build Java services in Berlin. No German required. We offer visa sponsorship.","Eligible"),
            ("Senior Java Engineer","Prior experience with Java is required. Terraform and Rust are mandatory. We offer visa sponsorship.","Review"),
            ("Senior Java Engineer","Short alert: Java in Berlin.","Review"),
            ("Senior Java Engineer","Use Java and Spring Boot. You must already have the right to work in Germany.","Review")]
        for title,desc,decision in rows:
            with self.subTest(title=title,desc=desc):
                r=evaluate(desc,title)
                self.assertEqual(decision,r["decision"])
                if decision=="Eligible":
                    self.assertEqual(100,r["score"])
                else:
                    self.assertLess(r["score"] or 0,80)

    def test_deutsch_cefr_and_rights(self):
        desc="Java Entwickler für Backenddienste. Deutschkenntnisse auf C1-Niveau erforderlich. Wir bieten Unterstützung beim Visum."
        for level,decision in [("B1","Review"),("C1","Eligible"),("C2","Eligible")]:
            self.assertEqual(decision,evaluate(desc,p=PROFILE.model_copy(update={"german":level}))["decision"])
        self.assertTrue(evaluate("Wir suchen Java Entwickler. Kein Visa Sponsoring möglich. Standort Berlin.")["conflict"])
        self.assertEqual("Review",evaluate(desc+" Wohnsitz in Deutschland erforderlich.",p=PROFILE.model_copy(update={"german":"C2","authorised":"Yes"}))["decision"])

    def test_required_vs_optional(self):
        sample=BASE["description"]+"\nNice to have:\n- Terraform\n- Rust\nRequirements:\n- Kafka"
        r=evaluate(sample)
        self.assertEqual(["Rust","Terraform"],r["optional"])
        self.assertFalse(r["required_gaps"])
        self.assertEqual("Review",evaluate(sample+"\n- Kotlin")["decision"])

    def test_salary_and_experience(self):
        desc=BASE["description"]+" Annual salary €80,000 to €95,000. At least 9 years of experience."
        result=evaluate(desc,p=PROFILE.model_copy(update={"minimum_eur":105000}))
        self.assertEqual(95000,result["max_eur"])
        self.assertEqual(9,result["minimum_years"])
        self.assertEqual(0,result["factors"]["Salary"])
        self.assertEqual(0,result["factors"]["Experience"])
        self.assertEqual("Review",result["decision"])
        self.assertIsNone(euro_range("Monthly salary of €70k to €80k"))
        self.assertIsNone(euro_range("Salary USD 90000 to 130000"))
        self.assertEqual(120000,euro_range("Jahresgehalt 90.000 bis 120.000 EUR"))

    def test_unconfirmed_sponsorship(self):
        for fragment in ("Do you require visa sponsorship?", "Visa sponsorship may be considered.",
                         "Visa sponsorship is not guaranteed.", "Please confirm whether you require visa sponsorship."):
            r=evaluate("Build Java for our engineering team based in Berlin. "+fragment)
            self.assertEqual("Review",r["decision"],fragment)
            self.assertNotEqual("Support mentioned",r["visa"])

    def test_mixed_clauses(self):
        r=evaluate("Build scalable services. Kotlin is required, Rust preferred. Visa sponsorship available.")
        self.assertEqual(["Kotlin"],r["required_gaps"])
        self.assertEqual(["Rust"],r["optional"])

    def test_undisclosed_info(self):
        r=evaluate(BASE["description"])
        self.assertIsNone(r["factors"]["Languages"])
        self.assertIsNone(r["factors"]["Salary"])
        self.assertIsNone(r["factors"]["Experience"])
        self.assertEqual(65,r["available"])


class QueueFlow(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env=patch.dict(os.environ,{"JOBPILOT_HOME":self.tmp.name})
        env.start()
        self.addCleanup(env.stop)
        network=patch("jobpilot.sources.build_opener",side_effect=AssertionError("No outbound calls"))
        network.start()
        self.addCleanup(network.stop)
        self.client=TestClient(app,base_url="http://127.0.0.1:8765",headers={"X-JobPilot":"local"})
        self.addCleanup(self.client.close)
        self.set_profile(PROFILE)
        self.set_settings()

    def set_profile(self,p):
        r=self.client.put("/api/live/profile",json=p.model_dump())
        self.assertEqual(200,r.status_code,r.text)

    def set_settings(self,**changes):
        r=self.client.put("/api/live/sources",json=changes)
        self.assertEqual(200,r.status_code,r.text)

    def add(self,**changes):
        r=self.client.post("/api/live/jobs",json={**BASE,**changes})
        self.assertEqual(200,r.status_code,r.text)
        return r.json()["id"]

    def state(self):
        return self.client.get("/api/live/state").json()

    def prepare(self):
        return self.client.post("/api/live/prepare",json={}).json()

    def test_cap_and_staleness(self):
        for i in range(12):
            self.add(company=f"Employer {i}",url=f"https://example.invalid/jobs/{i}")
        self.assertEqual(10,self.prepare()["prepared"])
        self.assertEqual(10,self.prepare()["reused"])
        batch=self.client.get("/api/live/daily.zip")
        with ZipFile(BytesIO(batch.content)) as z:
            self.assertEqual(61,len(z.namelist()))
            self.assertIsNone(z.testzip())
            self.assertIn("PRIVATE_Index.txt",z.namelist())
            self.assertEqual(10,sum(x.endswith("Resume.pdf") for x in z.namelist()))
        self.set_profile(PROFILE.model_copy(update={"phone":"new number"}))
        self.assertEqual(400,self.client.get("/api/live/daily.zip").status_code)
        self.set_settings(daily_limit=2)
        self.assertEqual(2,self.prepare()["prepared"])

    def test_locked_profile(self):
        self.set_profile(PROFILE.model_copy(update={"verified":False}))
        self.add()
        result=self.prepare()
        self.assertTrue(result["verification_needed"])
        self.assertEqual(1,result["selected"])
        self.assertEqual(0,result["prepared"])
        self.assertEqual(400,self.client.get("/api/live/daily.zip").status_code)

    def test_individual_kit_edits_invalidated(self):
        i=self.add()
        self.prepare()
        request=self.client.post(f"/api/live/jobs/{i}/kit",json={"letter":"Revised text","notes":"Private journal","answers":{"Notice period":"15 days"}})
        self.assertEqual(200,request.status_code)
        self.assertFalse(self.state()["jobs"][0]["prepared"])
        self.assertEqual(400,self.client.get("/api/live/daily.zip").status_code)
        self.assertEqual(0,self.prepare()["reused"])
        with ZipFile(BytesIO(self.client.get("/api/live/daily.zip").content)) as z:
            notes=z.read(next(n for n in z.namelist() if n.endswith("_Answers.txt"))).decode()
            self.assertIn("15 days",notes)
            self.assertNotIn("Private journal",notes)
        self.assertEqual("Inbox",self.state()["jobs"][0]["status"])

    def test_earlier_submission_suppresses_second_site(self):
        i=self.add(url="https://www.linkedin.com/jobs/view/101")
        self.client.post(f"/api/live/jobs/{i}/status",json={"confirmed":True,"status":"Applied"})
        j=self.add(title="Senior Java Engineer (m/w/d)",company="Sample Bank GmbH",location="Berlin")
        self.assertEqual(0,self.prepare()["selected"])
        other=next(job for job in self.state()["jobs"] if job["id"]==j)
        self.assertEqual(i,other["duplicate_of"])
        self.client.put(f"/api/live/jobs/{j}/distinct",json={"distinct":True})
        self.assertEqual(1,self.prepare()["selected"])
        self.client.put(f"/api/live/jobs/{j}/distinct",json={"distinct":False})
        self.assertEqual(0,self.prepare()["selected"])

    def test_cross_site_copy_and_different_cities(self):
        self.add(url="https://linkedin.com/jobs/view/201")
        self.add()
        self.add(url="https://third.example/jobs/1",location="Hamburg")
        self.assertEqual(2,self.prepare()["prepared"])
        self.assertEqual(1,sum(x["queue"]=="Duplicate" for x in self.state()["jobs"]))

    def test_first_seen_and_publication_dates(self):
        old=(datetime.now(timezone.utc)-timedelta(hours=26)).isoformat()
        self.add(published=old)
        self.add(company="No Date",url="https://bank.example/jobs/3")
        self.set_settings(age_hours=24,first_seen=False)
        rows=self.state()["jobs"]
        self.assertEqual({"Review","Older"},{j["queue"] for j in rows})
        self.assertEqual(0,self.prepare()["selected"])
        self.set_settings(age_hours=48,first_seen=False)
        self.assertEqual(1,self.prepare()["selected"])
        self.set_settings(age_hours=48,first_seen=True)
        self.assertEqual(2,self.prepare()["selected"])

    def test_demo_and_live_are_distinct(self):
        r=self.client.post("/api/demo/prepare",json={}).json()
        self.assertEqual(2,r["prepared"])
        self.assertEqual(200,self.client.get("/api/demo/daily.zip").status_code)
        self.assertEqual(404,self.client.post("/api/demo/daily",json={}).status_code)
        self.assertEqual(400,self.client.get("/api/live/daily.zip").status_code)

    def test_sync_questions_and_partial_failure(self):
        self.set_settings(feeds=[GREEN,{"kind":"Lever","token":"bank","company":"Other"}])
        questions={"questions":[{"label":"Why this company?"},{"label":"Email","fields":[{"name":"email"}]},
                                {"label":"Gender?"},{"label":"Privacy consent"}],
                   "demographic_questions":{"questions":[{"label":"Excluded demographic question"}]}}
        with patch("jobpilot.sources.read_json",side_effect=[{"jobs":[GH_ITEM]},TimeoutError(),questions]) as fetch:
            result=self.client.post("/api/live/daily",json={}).json()
            self.assertEqual(1,result["prepared"])
            self.assertEqual(1,result["questions"])
            self.assertEqual(1,len(result["errors"]))
            self.assertEqual("https://boards-api.greenhouse.io/v1/boards/bank/jobs/812?questions=true",fetch.call_args.args[0])
        self.assertEqual("Why this company?",self.client.get("/api/live/jobs/1").json()["questions"])
        with patch("jobpilot.sources.read_json",side_effect=[{"jobs":[GH_ITEM]},[]]) as fetch:
            self.assertEqual(1,queue.daily()["reused"])
            self.assertEqual(2,fetch.call_count)

    def test_expiration_requires_two_full_scans(self):
        self.set_settings(feeds=[GREEN])
        data={"jobs":[GH_ITEM]}
        with patch("jobpilot.sources.read_json",side_effect=[data,TimeoutError(),{"jobs":[{}]},{"jobs":[]},{"jobs":[]},data]):
            for expected in ("Candidate","Candidate","Candidate","Review","Inactive","Candidate"):
                sources.sync()
                self.assertEqual(expected,self.state()["jobs"][0]["queue"])

    def test_external_changes_leave_user_edits_intact(self):
        self.set_settings(feeds=[GREEN])
        with patch("jobpilot.sources.read_json",return_value={"jobs":[GH_ITEM]}):
            sources.sync()
            saved=self.client.get("/api/live/jobs/1").json()
            listing={k:saved[k] for k in Job.model_fields}
            listing["description"]+=" My edit."
            self.client.put("/api/live/jobs/1",json=listing)
            sources.sync()
            self.assertEqual("Review",self.state()["jobs"][0]["queue"])
            self.assertIn("My edit.",self.client.get("/api/live/jobs/1").json()["description"])

    def test_first_release_database(self):
        import sqlite3
        with storage.connect("live") as db:
            storage.add(db,Job(**BASE))
            db.execute("UPDATE jobs SET notes='old notes',status='Shortlisted',letter='my custom draft'")
            storage.save(db,"sources",{"feeds":[],"gmail":False})
        with sqlite3.connect(Path(self.tmp.name)/"live.sqlite3") as db:
            for t in ("packets","listings","distinct_jobs"):
                db.execute("DROP TABLE "+t)
        self.assertEqual(1,self.prepare()["prepared"])
        d=self.client.get("/api/live/jobs/1").json()
        self.assertEqual(("old notes","Shortlisted","my custom draft"),(d["notes"],d["status"],d["letter"]))

    def test_migration_copy_and_no_overwrite(self):
        from jobpilot.migrate import transfer
        import sqlite3
        self.add()
        root=Path(self.tmp.name)
        old=root/"live.sqlite3"
        original=old.read_bytes()
        new=root/"new"/"private"/"live.sqlite3"
        self.assertEqual(1,transfer(old,new))
        with sqlite3.connect(new) as db:
            self.assertEqual(1,db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0])
        with self.assertRaises(ValueError):
            transfer(old,new)
        self.assertEqual(original,old.read_bytes())

    def test_ashby(self):
        source=Feed(kind="Ashby",company="Bank",token="bank")
        row={"title":"Senior Java Engineer","jobUrl":"https://jobs.ashbyhq.com/bank/abc","publishedAt":"2026-01-01T10:00:00+01:00",
             "location":"Amsterdam","secondaryLocations":[{"location":"Berlin"}],"descriptionPlain":BASE["description"],"isListed":True}
        with patch("jobpilot.sources.read_json",return_value={"jobs":[row,{**row,"isListed":False}]}) as fetch:
            jobs,skipped=sources.board(source,Settings())
            self.assertEqual((1,0),(len(jobs),skipped))
            self.assertEqual("2026-01-01T09:00:00+00:00",jobs[0].published)
            self.assertEqual(jobs[0].url,canonical(jobs[0].url+"/application"))
            self.assertTrue(fetch.call_args.args[0].startswith("https://api.ashbyhq.com/posting-api/job-board/"))

    def test_smartrecruiters_public_paging(self):
        source=Feed(kind="SmartRecruiters",company="Bank",token="bank")
        entry={"name":"Senior Java Engineer","id":"456","location":{"country":"de","city":"Berlin"}}
        detail={"postingUrl":"https://jobs.smartrecruiters.com/bank/456-title","jobAd":{"sections":{"jobDescription":{"text":"<p>Java jobs</p>"}}}}
        pages=[{"offset":0,"totalFound":2,"content":[entry]},detail,
               {"offset":1,"totalFound":2,"content":[{**entry,"id":"789","name":"Sales"}]}]
        with patch("jobpilot.sources.read_json",side_effect=pages) as fetch:
            jobs,skipped=sources.board(source,Settings())
            self.assertEqual("Java jobs",jobs[0].description)
            self.assertEqual(0,skipped)
            self.assertIn("destination=PUBLIC",fetch.call_args.args[0])
            self.assertIn("offset=1",fetch.call_args.args[0])
            self.assertIn("/postings/456",fetch.call_args_list[1].args[0])

    def test_closed_is_not_prepared(self):
        idx=self.add()
        self.prepare()
        self.client.post(f"/api/live/jobs/{idx}/status",json={"status":"Closed"})
        self.assertEqual(400,self.client.get("/api/live/daily.zip").status_code)
        self.assertEqual(0,self.prepare()["selected"])


if __name__=="__main__":
    unittest.main()
