"""No external requests. Run first with a clean source tree and a temporary tracker."""
from datetime import date,datetime,timezone,timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile
import json
import os
from fastapi.testclient import TestClient
from jobpilot import storage,workflow,today
from jobpilot.domain import Job,Profile,analyse
from jobpilot.app import app

ROOT=Path(__file__).resolve().parents[1]
P=Profile.model_validate_json((ROOT/'examples/profile.json').read_text(encoding="utf-8"))
J=dict(company="Sample Bank",title="Senior Java Engineer",url="https://jobs.example.invalid/1",location="Berlin",
       description="We process payments with Java, Kafka and Spring Boot. We offer visa sponsorship. Our interview process includes a coding challenge.")
BASE="/api/live"


class Evidence(TestCase):
    def evaluate(self,phrase):
        return analyse(Job(**{**J,"description":"We build Java services for banking and financial technology. "+phrase}),P)

    def test_positive_strength(self):
        for clause,level,score in [
            ("Visa sponsorship available.","Explicit",3),
            ("Wir bieten Unterstützung beim Visum.","Explicit",3),
            ("Visa sponsorship may be available.","Conditional",2),
            ("We offer visa sponsorship for some roles.","Company only",1),
            ("Relocation assistance available.","Unclear",0),
            ("We will not provide immigration support.","Unavailable",0),
            ("You must have existing work rights.","Existing rights",0),
            ("We sponsor visas. You must already have the right to work in Germany.","Conflicting",0),
            ("Do you need visa sponsorship?","Unclear",0),
            ("Visa support is not guaranteed.","Conditional",2),
            ("Visa sponsorship not specified.","Unclear",0),
            ("Visa support is unavailable.","Unavailable",0),
            ("No explicit evidence of visa support.","Unclear",0)]:
            with self.subTest(clause=clause):
                info=self.evaluate(clause)
                m=info['mobility']
                self.assertEqual((level,score),(m['level'],m['strength']))
                self.assertEqual(score==3,info["decision"]=="Eligible")

    def test_relocation_and_specialist_gap(self):
        for s,move in [('Relocation package offered.','Explicit'),('No relocation package.','Unavailable'),
                       ('Our Berlin relocation team offers visa support.','Mention only'),('Umzugshilfe verfügbar.','Explicit'),('Relocation assistance may be available.','Conditional')]:
            self.assertEqual(self.evaluate(s)['mobility']['relocation'],move)
        j=self.evaluate("AI agents for Java services. 4 years of production AI agents required. Visa sponsorship available.")
        self.assertIn("Enterprise AI",j["preference"]["labels"])
        self.assertEqual('Review',j['decision'])
        self.assertTrue(j["preference"]["check"])


class Pipeline(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        for context in (patch.dict(os.environ,{"JOBPILOT_HOME":tmp.name,"OPENAI_API_KEY":"","JOBPILOT_MODEL":""}),
                        patch("jobpilot.sources.build_opener",side_effect=AssertionError("No network"))):
            context.start()
            self.addCleanup(context.stop)
        self.c=TestClient(app,base_url="http://127.0.0.1:8765",headers={"X-JobPilot":"local"})
        self.addCleanup(self.c.close)
        self.assertEqual(200,self.c.put(BASE+"/profile",json=P.model_dump()).status_code)
        self.cfg()

    def cfg(self,**settings):
        self.assertEqual(200,self.c.put(BASE+"/sources",json=settings).status_code)

    def job(self,**fields):
        r=self.c.post(BASE+"/jobs",json={**J,**fields})
        self.assertEqual(200,r.status_code,r.text)
        return BASE+"/jobs/"+str(r.json()['id'])

    def run_now(self):
        r=self.c.post(BASE+"/workflow",json={})
        self.assertEqual(200,r.status_code,r.text)
        return r.json()

    def stage(self,url,s):
        r=self.c.post(url+"/status",json={"status":s,"confirmed":True})
        self.assertEqual(200,r.status_code,r.text)

    def test_home(self):
        self.assertIn("today.js",self.c.get("/").text)
        self.assertEqual(200,self.c.get("/static/today.js").status_code)
        self.assertEqual(422,self.c.get(BASE+"/today?days=1").status_code)
        self.assertEqual(None,self.c.get(BASE+"/today").json()["stats"]["offer_rate"])

    def test_fit_only_uses_resume(self):
        j=self.job(description="Java and Kafka services. Docker, Kotlin required. Redis is optional. Visa sponsorship available.")
        self.c.post(BASE+"/stories",json={"title":"private note","body":"Kotlin and Docker personal story","tags":"Kotlin"})
        value=self.c.get(j).json()
        a=value['audit']
        self.assertEqual(['Kotlin'],a['missing'])
        self.assertEqual(['Docker'],a['needs_example'])
        self.assertEqual((4,3,2,75),(a['total'],a['covered'],a['backed'],a['coverage']))
        self.assertIn("Sample Bank",value["practice"][0]["question"])
        self.assertNotIn("personal story",str(a))

    def test_preference_and_hard_blocks(self):
        self.job(company="Regular",description="We operate Java services for a very large manufacturer. Visa support available.")
        self.job(url=J["url"]+"2",title="Senior Java Developer for Agentic AI")
        self.job(url=J["url"]+"3",title="Lead Kafka Architect",description=J["description"]+" We cannot sponsor visas.")
        self.job(url=J["url"]+"4",title="Principal Software Engineer",description="Develop Java and Kafka APIs for payments. Relocation package available.")
        plan=self.c.get(BASE+"/today").json()
        self.assertEqual([2,1],[r['id'] for r in plan['priorities']])
        self.assertEqual([4],[r['id'] for r in plan['review']])
        g=next(x for x in plan['employers'] if x['name']==J['company'])
        self.assertIn("coding challenge",g['process'][0]['text'])
        self.assertEqual(1,g['supported'])
        self.assertEqual(1,g['relocation'])
        self.assertEqual(2,self.run_now()["prepared"])
        self.cfg(use_preferences=False)
        self.assertTrue(all(j['priority']==j['score'] for j in self.c.get(BASE+"/state").json()['jobs']))

    def test_local_input_and_retry(self):
        folder=self.root/"inbox"
        folder.mkdir()
        csv="url,title,company,location,description\n"+','.join([J["url"],J["title"],J["company"],"Berlin","Our team builds banking software with Java. We offer visa sponsorship."])
        (folder/'good.csv').write_text(csv)
        (folder/'broken.csv').write_text('wrong file type')
        (folder/'alert.eml').write_bytes((ROOT/'examples/alerts.eml').read_bytes())
        first=self.run_now()
        self.assertEqual(2,first['incoming']['files'])
        self.assertEqual(1,first["prepared"])
        self.assertEqual(1,len(first["errors"]))
        (folder/'fixed.csv').write_text(csv)
        (folder/'broken.csv').write_text(csv.replace(J['url'],J['url']+"2").replace("Sample Bank","Another Company"))
        second=self.run_now()
        self.assertEqual(1,second['incoming']['files'])
        self.assertEqual(1,second["incoming"]["added"])
        self.assertFalse(second["errors"])
        self.assertEqual(1,second["reused"])
        self.assertEqual(2,second["prepared"])
        self.assertEqual(0,self.run_now()['incoming']['added'])
        self.assertTrue((folder/'good.csv').exists())

    def test_downloads_opt_in(self):
        d=self.root/"Downloads"
        d.mkdir()
        for name in ["jobpilot-roles.csv","unrelated.csv"]:
            (d/name).write_text("url,title,company\nhttps://example.invalid/"+name+",Lead Java,Example")
        with patch("jobpilot.intake.Path.home",return_value=self.root):
            self.assertEqual(0,self.run_now()["incoming"]["added"])
            self.cfg(download_csv=True)
            self.assertEqual(1,self.run_now()["incoming"]["added"])

    def test_placeholder_enrichment_does_not_overwrite_edits(self):
        alert=(ROOT/"examples/alerts.eml").read_bytes()
        self.c.post(BASE+"/import?filename=alerts.eml",content=alert)
        saved=self.c.get(BASE+"/state").json()["jobs"][0]
        csv="url,title,company,location,description\n"+saved["url"]+",Senior Java Engineer,Real Company,Berlin,Java engineer"
        url=BASE+"/import?filename=a.csv"
        result=self.c.post(url,content=csv).json()
        self.assertEqual(1,result["enriched"])
        self.assertEqual(1,self.c.post(url,content=csv.replace("Real","Other")).json()["duplicates"])
        self.assertEqual("Real Company",self.c.get(BASE+"/jobs/1").json()["company"])

    def test_gmail_requires_setting_and_stays_separate(self):
        with patch("jobpilot.followups.gmail",return_value=([],1,True)) as get:
            self.run_now()
            get.assert_not_called()
            self.cfg(reply_sync=True)
            result=self.run_now()
            self.assertEqual(1,result["mail"]["skipped"])
            self.assertTrue(result["errors"])
            get.assert_called_once()
            with patch('jobpilot.followups.gmail',side_effect=AssertionError()) as unsafe:
                demo=self.c.post("/api/demo/workflow",json={}).json()
                unsafe.assert_not_called()
                self.assertEqual(2,demo["prepared"])
                self.assertEqual(3,demo["mail"]["added"])
                self.assertEqual([],demo["errors"])
                self.assertEqual([],self.c.get(BASE+"/followups").json())

    def test_partial_failure_and_locks(self):
        self.job()
        with workflow.exclusive("live"):
            self.assertEqual(400,self.c.post(BASE+"/workflow",json={}).status_code)
        with patch('jobpilot.sources.sync',side_effect=RuntimeError('private error details')):
            result=self.run_now()
        self.assertNotIn('private error',str(result))
        self.assertEqual(1,len(result["errors"]))
        self.assertEqual(1,result["prepared"])
        self.assertEqual(1,self.c.get(BASE+"/today").json()["runs"][0]["errors"])

    def test_automatic_reminder_and_stage_history(self):
        url=self.job()
        self.cfg(follow_days=4)
        self.stage(url,"Applied")
        self.stage(url,"Applied")
        self.assertEqual(0,self.run_now()["reminders"])
        items=self.c.get(BASE+"/followups").json()
        self.assertEqual(1,len(items))
        self.assertEqual((date.today()+timedelta(days=4)).isoformat(),items[0]["due"])
        self.assertEqual("Planned",items[0]["state"])
        cal=self.c.get(BASE+"/reminders.ics").text
        self.assertIn("BEGIN:VEVENT",cal)
        self.assertNotIn("mailto:",cal)
        for status in ["Interview","Offer","Interview","Offer","Closed"]:
            self.stage(url,status)
        self.assertNotIn("BEGIN:VEVENT",self.c.get(BASE+"/reminders.ics").text)
        stats=self.c.get(BASE+"/today?days=30").json()["stats"]
        self.assertEqual((1,1,1,1),tuple(stats[k] for k in ["applied","interviews","offers","closed"]))
        self.assertEqual(100,stats["interview_rate"])
        self.assertEqual(1,stats["channels"][0]["offers"])
        with storage.connect("live") as db:
            db.execute("UPDATE jobs SET applied=?",((datetime.now(timezone.utc)-timedelta(days=42)).isoformat(),))
        self.assertEqual(0,self.c.get(BASE+"/today?days=30").json()["stats"]["applied"])
        self.assertEqual(1,self.c.get(BASE+"/today?days=90").json()["stats"]["applied"])

    def test_user_reminders_and_backfill(self):
        self.cfg(reminders=False,export_brief=False)
        url=self.job()
        self.stage(url,"Applied")
        self.assertFalse(self.c.get(BASE+"/followups").json())
        self.cfg()
        self.assertEqual(1,self.run_now()["reminders"])
        self.c.request("DELETE",BASE+"/followups/1?revision=1",json={})
        self.assertEqual(0,self.run_now()["reminders"])
        self.c.post(BASE+"/followups",json={"job":1,"subject":"My manual note"})
        self.stage(url,"Closed")
        self.assertEqual("Review",self.c.get(BASE+"/followups").json()[0]["state"])

    def test_output_privacy_and_stale_cache(self):
        j=self.job(title="Senior Java Engineer <script>alert(1)</script>")
        self.c.post(BASE+"/followups",json={"job":1,"subject":"PRIVATE SUBJECT"})
        self.assertEqual(1,self.run_now()["prepared"])
        folder=self.root/"daily"
        brief=(folder/'JobPilot-Today.html').read_text(encoding='utf-8')
        self.assertIn('&lt;script&gt;',brief)
        self.assertNotIn('<script>',brief)
        self.assertNotIn('PRIVATE SUBJECT',brief)
        self.assertNotIn('PRIVATE SUBJECT',self.c.get(BASE+'/reminders.ics').text)
        archive=folder/"JobPilot-Packets.zip"
        with ZipFile(archive) as packet:
            self.assertIsNone(packet.testzip())
            self.assertEqual(7,len(packet.namelist()))
        self.stage(j,"Applied")
        self.assertEqual(0,self.run_now()["prepared"])
        self.assertFalse(archive.exists())
        self.assertIn('BEGIN:VEVENT',(folder/'JobPilot-Reminders.ics').read_text())

    def test_changed_ai_request_cannot_use_old_review(self):
        url=self.job()
        before=self.c.get(url).json()
        self.c.put(BASE+"/profile",json={**P.model_dump(),"location":"Changed"})
        with patch.dict(os.environ,{"OPENAI_API_KEY":"fake","JOBPILOT_MODEL":"sample"}),patch("jobpilot.research.interview") as request:
            r=self.c.post(url+"/study/interview",json=dict(title=before["title"],company=before["company"],
                     confirmed=True,version=before["context_version"]))
            self.assertEqual(400,r.status_code)
            request.assert_not_called()
