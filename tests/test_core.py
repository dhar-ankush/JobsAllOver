"""Offline contracts. No account, keys, personal data, browser or external requests."""
import base64
import json
import os
from io import BytesIO
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch, MagicMock
from pathlib import Path

from fastapi.testclient import TestClient
from pypdf import PdfReader
from docx import Document
from jobpilot import storage, sources, domain, documents
from jobpilot.app import app

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "examples"
ROLE = {"url":"https://www.linkedin.com/comm/jobs/view/123?trk=mail",
        "company":"Test Systems","title":"Senior Java Engineer","location":"Berlin",
        "description":"Design Java and Kafka applications with Docker and PostgreSQL. Visa sponsorship available.",
        "questions":"What is your notice period?\nHow many years of production Java experience do you have?"}


class LocalFlow(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = patch.dict(os.environ, {"JOBPILOT_HOME":tmp.name,"OPENAI_API_KEY":"","JOBPILOT_MODEL":""})
        env.start()
        self.addCleanup(env.stop)
        self.client = TestClient(app,base_url="http://127.0.0.1:8765", headers={"X-JobPilot":"local"})
        self.addCleanup(self.client.close)
        self.p = json.loads((SAMPLE/"profile.json").read_text(encoding="utf-8"))
        self.p["notice"] = "45 days"
        self.path = "/api/live/jobs"
        block = patch("jobpilot.sources.build_opener", side_effect=AssertionError("Network disabled in tests"))
        block.start()
        self.addCleanup(block.stop)

    def role(self, **kwargs):
        r=self.client.post(self.path,json={**ROLE,**kwargs})
        self.assertEqual(200,r.status_code,r.text)
        return self.path+"/"+str(r.json()["id"])

    def verify(self):
        r=self.client.put("/api/live/profile",json=self.p)
        self.assertEqual(200,r.status_code,r.text)

    def test_static(self):
        for route in ["/","/static/app.js","/static/style.css","/static/fill.js","/static/mark.svg"]:
            r=self.client.get(route)
            self.assertEqual(200,r.status_code)
            self.assertEqual("no-store",r.headers["Cache-Control"])
            self.assertIn("frame-ancestors 'none'",r.headers["content-security-policy"])

    def test_local_only(self):
        self.assertEqual(403,self.client.get("/",headers={"host":"remote.example"}).status_code)
        self.assertEqual(403,self.client.get("/",headers={"origin":"https://site.example"}).status_code)
        self.assertEqual(403,self.client.post(self.path,headers={"X-JobPilot":""},json=ROLE).status_code)

    def test_practice_receipt_never_enters_live(self):
        sample=self.client.get("/api/demo/state").json()
        self.assertEqual(6,len(sample["jobs"]))
        r=self.client.post("/api/demo/jobs/1/receipt",json={"first_name":"Example","email":"sample@example.invalid"})
        self.assertEqual(r.status_code,200)
        row=self.client.get("/api/demo/jobs/1").json()
        self.assertEqual("Applied",row["status"])
        self.assertIn("Practice receipt",row["history"][0]["action"])
        self.assertEqual([],self.client.get("/api/live/state").json()["jobs"])
        self.assertEqual(404,self.client.post(self.path+"/1/receipt",json={}).status_code)

    def test_manual_to_application_and_export(self):
        self.verify()
        path=self.role()
        j=self.client.get(path).json()
        self.assertEqual(100,j["score"])
        self.assertEqual("Support mentioned",j["visa"])
        self.assertIsNone(j["assist"])
        self.assertEqual("45 days",j["answers"]["What is your notice period?"])
        self.assertEqual("",j["answers"]["How many years of production Java experience do you have?"])
        self.assertIn("Test Systems",j["letter"])
        self.assertEqual(200,self.client.post(path+"/kit",json={"letter":"Edited letter","answers":{"Notice period":"60 days"},"notes":"Follow up Tuesday"}).status_code)
        self.assertEqual(400,self.client.post(path+"/status",json={"status":"Applied"}).status_code)
        self.assertEqual(200,self.client.post(path+"/status",json={"status":"Applied","confirmed":True}).status_code)
        applied=self.client.get(path).json()
        self.assertTrue(applied["applied"])
        self.assertEqual("Applied",applied["status"])
        self.assertIn("Follow up Tuesday",self.client.get("/api/live/tracker.csv").text)
        self.assertEqual("60 days",applied["answers"]["Notice period"])
        self.assertEqual("Edited letter",applied["letter"])

    def test_dedup_on_reimport_preserves_notes(self):
        path=self.role()
        self.client.post(path+"/kit",json={"letter":"Keep","answers":{},"notes":"Keep notes"})
        self.client.post(path+"/status",json={"status":"Shortlisted"})
        r=self.client.post(self.path,json={**ROLE,"url":"https://de.linkedin.com/jobs/view/senior-engineer-123/?refId=abc"})
        self.assertTrue(r.json()["duplicate"])
        self.assertEqual("Keep notes",self.client.get(path).json()["notes"])
        self.assertEqual("Shortlisted",self.client.get(path).json()["status"])

    def test_edit_updates_score_without_changing_link(self):
        self.verify()
        path=self.role(description="")
        self.assertIsNone(self.client.get(path).json()["score"])
        self.assertEqual(100,self.client.put(path,json=ROLE).json()["score"])
        self.assertEqual(400,self.client.put(path,json={**ROLE,"url":"https://company.example/23"}).status_code)

    def test_import_csv_and_email(self):
        for filename in ["alerts.eml","jobs.csv"]:
            content=(SAMPLE/filename).read_bytes()
            url="/api/live/import?filename="+filename
            for i in range(2):
                r=self.client.post(url,content=content,headers={"Content-Type":"application/octet-stream"})
                self.assertEqual(r.json(),{"added":1-i,"duplicates":i})
        self.assertEqual(2,len(self.client.get("/api/live/state").json()["jobs"]))

    def test_reject_csv_no_partial_import(self):
        content=b"title,company,url\nJob,Good,https://good.example/1\nJob,Bad,javascript:bad\n"
        r=self.client.post("/api/live/import?filename=jobs.csv",content=content)
        self.assertEqual(400,r.status_code)
        self.assertEqual([],self.client.get("/api/live/state").json()["jobs"])

    def test_excel_formula_guard(self):
        self.role(company="=1+1")
        self.assertIn("'=1+1", self.client.get("/api/live/tracker.csv").text)

    def test_export_requires_review(self):
        path=self.role()
        self.assertEqual(400,self.client.get(path+"/document/resume.pdf").status_code)
        self.assertEqual(422,self.client.put("/api/live/profile",json={"verified":True}).status_code)

    def test_readable_pdf_and_word(self):
        self.verify()
        path=self.role()
        for kind in ("resume","letter"):
            output=self.client.get(path+"/document/"+kind+".pdf")
            pdf=PdfReader(BytesIO(output.content))
            text=" ".join(page.extract_text() for page in pdf.pages)
            self.assertIn(self.p["name"],text)
            self.assertIn("Example Systems" if kind=="resume" else "Test Systems",text)
            word=Document(BytesIO(self.client.get(path+"/document/"+kind+".docx").content))
            self.assertEqual(self.p["name"],word.paragraphs[0].text)

    def test_application_packet(self):
        from zipfile import ZipFile
        path = self.role()
        self.assertEqual(400,self.client.get(path+"/packet.zip").status_code)
        self.verify()
        with ZipFile(BytesIO(self.client.get(path+"/packet.zip").content)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(6,len(archive.namelist()))
            self.assertTrue(archive.read("Resume.pdf").startswith(b"%PDF"))
            answers = archive.read("PRIVATE_Screening_Answers.txt").decode("utf-8-sig")
            self.assertIn("REVIEW REQUIRED",answers)
            self.assertIn("Notice period\r\n45 days",answers)

    def test_review_first_legacy_one_click_disabled(self):
        self.verify()
        url="https://job-boards.eu.greenhouse.io/sample/jobs/2244"
        gh=self.role(url=url)
        with patch("jobpilot.review.assist.launch") as launch:
            self.assertEqual(404,self.client.post(gh+"/assist",json={"confirmed":True,"attach":True}).status_code)
            self.assertEqual(400,self.client.post(gh+"/review/start",json={"destination":url}).status_code)
            self.assertEqual(422,self.client.post(gh+"/review/start",json={"confirmed":True,"destination":url,"attach":True}).status_code)
            self.client.post(gh+"/status",json={"status":"Applied","confirmed":True})
            self.assertEqual(400,self.client.post(gh+"/review/start",json={"confirmed":True,"destination":url}).status_code)
            launch.assert_not_called()

    def test_public_feeds_and_partial_outage(self):
        gh={"jobs":[{"title":"Backend Developer","absolute_url":"https://job-boards.greenhouse.io/sample/jobs/3456",
                    "location":{"name":"Berlin"},"content":"&lt;p&gt;Kafka&lt;/p&gt;"},
                   {"title":"Recruiter","location":{"name":"Berlin"},"absolute_url":"https://any.example/1"},
                   {"title":"Backend Developer","location":{"name":"New York"},"absolute_url":"https://any.example/2"}]}
        lever=[{"text":"Java Engineer","hostedUrl":"https://jobs.eu.lever.co/example/11",
                "categories":{"location":"Germany"},"descriptionPlain":"Software engineering",
                "lists":[{"content":"<li>Kafka</li>"}]}]
        cfg={"feeds":[{"kind":k,"token":"sample","company":"Test"} for k in ("Greenhouse","Lever EU","Lever")]}
        self.assertEqual(200,self.client.put("/api/live/sources",json=cfg).status_code)
        with patch("jobpilot.sources.read_json",side_effect=[gh,lever,TimeoutError(),gh,lever,TimeoutError()]) as reader:
            report=self.client.post("/api/live/sync",json={}).json()
            self.assertEqual(2,report["added"])
            self.assertEqual(1,len(report["errors"]))
            self.assertEqual(2,sources.sync()["duplicates"])
            self.assertIn("api.eu.lever.co",reader.call_args_list[1].args[0])
        self.assertEqual("Kafka",self.client.get(self.path+"/1").json()["description"])

    def test_gmail_read_only_alert_parsing(self):
        messages=MagicMock()
        messages.list.return_value.execute.return_value={"messages":[{"id":"999"}]}
        messages.get.return_value.execute.return_value={"raw":base64.urlsafe_b64encode((SAMPLE/"alerts.eml").read_bytes()).decode()}
        with patch("jobpilot.sources.gmail_service") as svc:
            svc.return_value.users.return_value.messages.return_value=messages
            jobs,skipped=sources.gmail_jobs()
        self.assertEqual(1,len(jobs))
        self.assertEqual(0,skipped)
        self.assertEqual("Backend Engineer, Payments",jobs[0].title)
        self.assertIn("newer_than:10d",messages.list.call_args.kwargs["q"])
        self.assertEqual(["list","get"],[c[0] for c in messages.method_calls])

    def test_optional_ai_opt_in_and_payload(self):
        self.verify()
        path=self.role()
        self.assertEqual(400,self.client.post(path+"/ai",json={"confirmed":True}).status_code)
        fake={"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":"Dear Hiring Team, test"}]}]}
        with patch.dict(os.environ,OPENAI_API_KEY="mock",JOBPILOT_MODEL="example"),patch("jobpilot.documents.read_json",return_value=fake) as read:
            self.assertEqual(400,self.client.post(path+"/ai",json={"confirmed":False}).status_code)
            read.assert_not_called()
            self.assertIn("test",self.client.post(path+"/ai",json={"confirmed":True}).json()["letter"])
            payload=read.call_args.args[1]
            for field in ("email","phone","notice"):
                self.assertNotIn(self.p[field],payload["input"])
            self.assertFalse(payload["store"])
            self.assertFalse(self.client.get(path).json()["custom"])

    def test_question_source_and_consent(self):
        self.verify()
        question = "Describe one recent project."
        path = self.role(questions=question+"\nWhat is your salary?")+"/answer"
        payload = {"confirmed":True,"question":question}
        with patch.dict(os.environ,OPENAI_API_KEY="mock",JOBPILOT_MODEL="example"),patch("jobpilot.documents.read_json") as reader:
            self.assertEqual(400,self.client.post(path,json=dict(payload,confirmed=False)).status_code)
            self.assertEqual(400,self.client.post(path,json=dict(payload,question="What is your salary?")).status_code)
            reader.assert_not_called()
            for evidence in ("Made up profile excerpt",self.p["summary"]):
                value=json.dumps({"answer":"A proposed draft","evidence":evidence})
                reader.return_value={"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":value}]}]}
                result=self.client.post(path,json=payload).json()
                self.assertEqual(bool(result["answer"]),evidence==self.p["summary"])

    def test_invalid_sources(self):
        r=self.client.put("/api/live/sources",json={"feeds":[{"token":"../wrong","kind":"Lever","company":"Test"}]})
        self.assertEqual(422,r.status_code)


class MatchLogic(unittest.TestCase):
    def test_sponsorship(self):
        for phrase,code in [("Visa sponsorship available","Support mentioned"),
                            ("Relocation package available","Unclear"),
                            ("No visa support is available","Blocked"),
                            ("We do not offer sponsorship","Blocked"),
                            ("Visa sponsorship is not available","Blocked"),
                            ("We cannot sponsor visas","Blocked"),
                            ("You must already have the right to work","Check eligibility")]:
            self.assertEqual(code,domain.sponsorship(phrase)[0],phrase)

    def test_skills_and_location(self):
        p=domain.Profile(skills=["Java","Spring Boot","Kafka","Azure"])
        job=domain.Job(**{**ROLE,"title":"Senior Backend Engineer","description":"Experience with JavaScript and Kafka. Maintain the messaging platform in Berlin."})
        result=domain.analyse(job,p)
        self.assertEqual(["Kafka"],result["matched"])
        self.assertEqual(["JavaScript"],result["gaps"])
        # 15/30 for skills and 15/15 for seniority. No other factor was measurable.
        self.assertEqual(45,result["available"])
        self.assertEqual(15,result["factors"]["Core skills"])
        self.assertEqual(67,result["score"])
        self.assertEqual("Review",result["decision"])
        self.assertTrue(result["place"])

    def test_job_urls_and_assist_limits(self):
        self.assertEqual("https://www.linkedin.com/jobs/view/123",domain.canonical("https://linkedin.com/jobs/search/?currentJobId=123&trk=ax"))
        lever="https://jobs.lever.co/team/4327395a-8e63-4572-9dfe-80671b03439e"
        self.assertEqual(lever+"/apply",domain.assist_url(lever+"/apply?lever-source=a"))
        for v in ["https://linkedin.com/jobs/view/123","https://jobs.lever.co.bad.example/aaa","https://boards.greenhouse.io/employer"]:
            self.assertIsNone(domain.assist_url(v))
        for url in ["http://example.com","javascript:alert(1)","https://a@jobs.lever.co/1","https://bad.com\\@linkedin.com/foo","https://linkedin.com/in/someone"]:
            with self.assertRaises(ValueError):
                domain.canonical(url)

    def test_edited_profile_reorders_existing_bullets(self):
        p=domain.Profile(experience="Employer\n- Built APIs.\n- Implemented Kafka.\n\nSecond\n- Built Java apps.")
        ordered=domain.ordered_experience(p,["Kafka"])
        self.assertEqual("Implemented Kafka.",ordered[0][1][0])
        self.assertEqual("Second",ordered[1][0])


if __name__=="__main__":
    unittest.main()
