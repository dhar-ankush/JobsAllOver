"""JobPilot 1.3 tests. Isolated SQLite workspaces, synthetic examples and stubbed AI calls."""
from io import BytesIO
import json
from pathlib import Path
import os
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfReader

from jobpilot import career, research
from jobpilot.app import app
from jobpilot.domain import Job, Profile

PROFILE=json.loads((Path(__file__).resolve().parents[1]/"examples"/"profile.json").read_text(encoding="utf-8"))
QUESTION="Describe a Kafka project."
ANSWER="I implemented a retryable Kafka import."
JOB=dict(title="Senior Java Developer",company="River Example",location="Berlin",url="https://company.example/1",
         description="We process incoming payments. Build Spring Boot services with Java and Kafka. Visa sponsorship available.",
         questions=QUESTION)
LIVE="/api/live"
KEYS={"OPENAI_API_KEY":"fake-api-key","JOBPILOT_MODEL":"fake-model"}


def pdf_text(content):
    return "\n".join(page.extract_text() for page in PdfReader(BytesIO(content)).pages)


def fake_interview(ref=1):
    items=[dict(topic="Design",question=f"What would you do in scenario {n}?",guide="Discuss queue processing and retries.",
                follow="How would you test it?",evidence_id=ref) for n in range(4)]
    return {"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":json.dumps({"cards":items})}]}]}


def fake_company(url="https://example.org/about"):
    text="River Example operates a test service. [1]"
    return {"status":"completed","output":[{"type":"web_search_call","status":"completed"},
            {"type":"message","content":[{"type":"output_text","text":text,
             "annotations":[{"type":"url_citation","title":"Example source","url":url,
                             "start_index":text.index("["),"end_index":len(text)}]}]}]}


class CareerTests(TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root=Path(folder.name)
        env=patch.dict(os.environ,{"JOBPILOT_HOME":folder.name,"OPENAI_API_KEY":"","JOBPILOT_MODEL":""})
        env.start()
        self.addCleanup(env.stop)
        wire=patch("jobpilot.sources.build_opener",side_effect=AssertionError("Network calls forbidden in tests"))
        wire.start()
        self.addCleanup(wire.stop)
        self.c=TestClient(app,base_url="http://127.0.0.1",headers={"X-JobPilot":"local"})
        self.addCleanup(self.c.close)
        self.p={**PROFILE,"summaries":{"lead":"I mentor the test engineering team.","ai":"I study AI adoption."}}
        self.save()
        self.path=self.create(1)

    def save(self):
        r=self.c.put(LIVE+"/profile",json=self.p)
        self.assertEqual(200,r.status_code,r.text)

    def create(self,n,**changes):
        data={**JOB,"url":f"https://company.example/{n}",**changes}
        r=self.c.post(LIVE+"/jobs",json=data)
        self.assertEqual(200,r.status_code,r.text)
        return LIVE+"/jobs/"+str(r.json()["id"])

    def lib(self,q=""):
        return self.c.get(LIVE+"/library",params={"q":q}).json()

    def approve(self,**changes):
        return self.c.post(self.path+"/approve",json={"question":QUESTION,"answer":ANSWER,"confirmed":True,**changes})

    def test_recommendations_and_switching(self):
        for key,rule in career.TRACKS.items():
            j=Job(**{**JOB,"title":rule["name"]})
            self.assertEqual(key,career.recommend(j)[0])
        r=self.c.put(self.path+"/variant",json={"key":"lead"}).json()
        self.assertEqual("lead",r["variant"]["key"])
        self.assertEqual("backend",r["variant"]["recommended"])
        self.assertEqual("lead",self.c.get(self.path).json()["variant"]["key"])
        self.assertEqual(400,self.c.put(self.path+"/variant",json={"key":"invented"}).status_code)
        self.assertEqual("backend",self.c.put(self.path+"/variant",json={"key":"auto"}).json()["variant"]["key"])

    def test_five_tracks_and_ten_documents(self):
        with ZipFile(BytesIO(self.c.get(LIVE+"/variants.zip").content)) as z:
            self.assertEqual(10,len(z.namelist()))
            self.assertIsNone(z.testzip())
            for k,rule in career.TRACKS.items():
                content=pdf_text(z.read(k+"/Resume_"+k+".pdf"))
                self.assertIn(rule["name"],content)
                doc=Document(BytesIO(z.read(k+"/Resume_"+k+".docx")))
                paras="\n".join(p.text for p in doc.paragraphs)
                self.assertIn(self.p["summaries"].get(k,self.p["summary"]),paras)
                self.assertLess(paras.index("Example Systems"),paras.index("Sample Freight"))

    def test_profile_guard_and_custom_summary_validation(self):
        self.p["verified"]=False
        self.save()
        self.assertEqual(400,self.c.get(LIVE+"/variants.zip").status_code)
        self.assertEqual(400,self.c.get(self.path+"/document/interview.pdf").status_code)
        self.assertEqual(400,self.approve().status_code)
        self.p["summaries"]={"other":"Q"}
        self.assertEqual(422,self.c.put(LIVE+"/profile",json=self.p).status_code)

    def test_search_and_stories(self):
        self.assertTrue(self.lib("kafka PostgreSQL")["records"])
        self.assertFalse(self.lib("unrelated token")["records"])
        story={"title":"An event issue","body":"Kafka replay example.","tags":"retries, ordering"}
        idx=self.c.post(LIVE+"/stories",json=story).json()["id"]
        self.assertEqual("story-"+str(idx),self.lib("ordering")["records"][0]["id"])
        self.assertFalse(any(x["custom"] for x in self.c.get("/api/demo/library").json()["records"]))
        path=LIVE+f"/stories/{idx}"
        self.assertEqual(200,self.c.put(path,json={**story,"body":"New text."}).status_code)
        self.assertEqual("New text.",self.lib("ordering")["records"][0]["text"])
        self.c.request("DELETE",path,json={})
        self.assertFalse(self.lib("ordering")["records"])

    def test_company_scope_exact_reuse_and_revocation(self):
        self.assertEqual(200,self.approve().status_code)
        same=self.create(2,questions="  DESCRIBE a Kafka project?  ")
        other=self.create(3,company="Different Bank")
        self.assertEqual(ANSWER,self.c.get(same).json()["answers"]["DESCRIBE a Kafka project?"])
        self.assertEqual("",self.c.get(other).json()["answers"][QUESTION])
        self.assertEqual(200,self.approve(across=True).status_code)
        self.assertEqual(ANSWER,self.c.get(other).json()["answers"][QUESTION])
        ref=next(r for r in self.lib()["approved"] if r["scope"]=="*")
        self.c.request("DELETE",LIVE+"/approved/"+str(ref["id"]),json={})
        self.assertEqual("",self.c.get(other).json()["answers"][QUESTION])
        self.assertEqual(ANSWER,self.c.get(same).json()["answers"]["DESCRIBE a Kafka project?"])

    def test_similar_prompt_never_prefills(self):
        self.approve()
        q="Describe a Kafka integration project."
        r=self.c.get(self.create(2,questions=q)).json()
        self.assertEqual("",r["answers"][q])
        self.assertEqual(ANSWER,r["reuse"]["suggestions"][q][0]["answer"])
        self.assertFalse(r["reuse"]["suggestions"][q][0]["exact"])

    def test_approval_safety_checks(self):
        self.assertEqual(400,self.approve(confirmed=False).status_code)
        self.assertEqual(400,self.approve(question="A made up question").status_code)
        self.assertEqual(400,self.approve(across=True,answer="Here at River Example I worked on Kafka").status_code)
        for q in ["Do you require sponsorship?","Expected salary in EUR?","What is your work permit status?",
                  "What is your notice period?","How many years of experience?","Are you eligible?",
                  "Was ist Ihr Gehalt?","What is your email?","Can you confirm consent?"]:
            self.assertFalse(career.reusable(q),q)
        self.assertEqual([],self.lib()["approved"])

    def test_seed_available_for_matching_upgrade_only(self):
        (self.root/"profile.json").write_text(json.dumps(self.p))
        self.p["summaries"]={}
        self.save()
        self.assertTrue(self.c.get(LIVE+"/state").json()["suggested_summaries"])
        self.assertFalse(self.c.get("/api/demo/state").json()["suggested_summaries"])
        self.p["name"]="Different Candidate"
        self.save()
        self.assertFalse(self.c.get(LIVE+"/state").json()["suggested_summaries"])

    def test_changed_profile_pauses_reuse(self):
        self.approve()
        self.p["phone"]="+1 202 555 0199"
        self.save()
        self.assertEqual("",self.c.get(self.path).json()["answers"][QUESTION])
        ref=self.lib()["approved"][0]
        self.assertFalse(ref["current"])
        self.c.put(LIVE+"/approved/"+str(ref["id"]),json={"confirmed":True,"answer":ANSWER,"question":QUESTION})
        self.assertEqual(ANSWER,self.c.get(self.path).json()["answers"][QUESTION])

    def test_overrides_survive_approval_and_track(self):
        self.c.post(self.path+"/kit",json={"letter":"A personal letter","notes":"Private message","answers":{QUESTION:"My answer."}})
        self.approve()
        current=self.c.put(self.path+"/variant",json={"key":"cloud"}).json()
        self.assertEqual("A personal letter",current["letter"])
        self.assertEqual("My answer.",current["answers"][QUESTION])
        self.assertNotIn(QUESTION,current["reuse"]["auto"])

    def test_skill_priority_and_trends(self):
        j=self.create(2,title="Senior Platform Engineer",company="Another Company",description=JOB["description"]+" Terraform is required. Redis is optional.")
        record=self.c.get(j).json()
        self.assertEqual("Required",record["gap_plan"][0]["level"])
        self.assertTrue(any(x["level"]=="Optional" and x["skill"]=="Redis" for x in record["gap_plan"]))
        trends=self.lib()["trends"]
        self.assertEqual(("Terraform",1),(trends[0]["skill"],trends[0]["required"]))
        self.assertNotIn("Redis",[x["skill"] for x in trends])
        self.c.post(j+"/status",json={"status":"Closed"})
        self.assertFalse(self.lib()["trends"])

    def test_private_guide_is_separate(self):
        self.c.put(self.path+"/company",json={"text":"Private employer memo","url":"https://example.org/about"})
        self.c.post(LIVE+"/stories",json={"title":"Practice only","body":"Kafka practice story.","tags":"Kafka"})
        with ZipFile(BytesIO(self.c.get(self.path+"/packet.zip").content)) as z:
            guide=pdf_text(z.read("PRIVATE_Interview_Guide.pdf"))
            self.assertIn("Private employer memo",guide)
            self.assertIn("Kafka practice story.",guide)
            for filename in ["Resume.pdf","Cover_Letter.pdf"]:
                employer=pdf_text(z.read(filename))
                self.assertNotIn("Private employer memo",employer)
                self.assertNotIn("Kafka practice story.",employer)
        self.assertEqual(400,self.c.put(self.path+"/company",json={"text":"Note","url":"javascript:bad"}).status_code)

    def test_cache_invalidation_by_track_and_library(self):
        for path,body,method in [(self.path+"/variant",{"key":"kafka"},"PUT"),
                                 (self.path+"/company",{"text":"Notes"},"PUT"),
                                 (self.path+"/approve",{"question":QUESTION,"answer":ANSWER,"confirmed":True},"POST"),
                                 (LIVE+"/stories",{"title":"Test","body":"Kafka practice."},"POST")]:
            self.assertEqual(1,self.c.post(LIVE+"/prepare",json={}).json()["prepared"])
            self.assertEqual(200,self.c.request(method,path,json=body).status_code)
            self.assertEqual(400,self.c.get(LIVE+"/daily.zip").status_code)
        self.c.post(LIVE+"/prepare",json={})
        with ZipFile(BytesIO(self.c.get(LIVE+"/daily.zip").content)) as z:
            self.assertTrue(any(f.endswith('PRIVATE_Interview_Guide.pdf') for f in z.namelist()))

    def generate(self,kind,confirmed=True):
        return self.c.post(self.path+"/study/"+kind,json=dict(confirmed=confirmed,company=JOB["company"],title=JOB["title"]))

    def test_generation_needs_confirmation(self):
        self.assertEqual(400,self.generate("research").status_code)
        with patch.dict(os.environ,KEYS),patch("jobpilot.research.read_json") as read:
            self.assertEqual(400,self.generate("interview",False).status_code)
            self.assertEqual(400,self.generate("research",False).status_code)
            # The demo route permits removal of existing notes only.
            self.assertEqual(405,self.c.post("/api/demo/jobs/1/study/research",json={}).status_code)
            self.c.post(LIVE+"/prepare",json={})
            read.assert_not_called()

    def test_source_backed_research_and_payload(self):
        with patch.dict(os.environ,KEYS),patch("jobpilot.research.read_json",return_value=fake_company()) as read:
            self.assertEqual(200,self.generate("research").status_code)
            body=read.call_args.args[1]
            self.assertEqual({"company":JOB["company"]},json.loads(body["input"]))
            self.assertEqual("web_search",body["tools"][0]["type"])
            self.assertFalse(body["store"])
            read.return_value=fake_company("http://example.org/bad")
            self.assertEqual(502,self.generate("research").status_code)
        saved=self.c.get(self.path).json()["company_info"]["web"]
        self.assertEqual("https://example.org/about",saved["refs"][0]["url"])
        self.assertEqual(1,saved["segments"][1]["ref"])
        self.assertIn("Example source",pdf_text(self.c.get(self.path+"/document/interview.pdf").content))

    def test_citationless_search_rejected(self):
        for change in ("missing","offset"):
            result=fake_company()
            part=result["output"][1]["content"][0]
            if change=="missing":
                part["annotations"]=[]
            else:
                part["annotations"][0]["end_index"]=10000
            with patch.dict(os.environ,KEYS),patch("jobpilot.research.read_json",return_value=result):
                self.assertEqual(502,self.generate("research").status_code)
        self.assertFalse(self.c.get(self.path).json()["company_info"]["web"])

    def test_generated_interview_is_grounded_and_private(self):
        self.c.post(LIVE+"/stories",json={"title":"Secret story","body":"Kafka private example."})
        with patch.dict(os.environ,KEYS),patch("jobpilot.research.read_json",return_value=fake_interview()) as read:
            self.assertEqual(200,self.generate("interview").status_code)
            payload=read.call_args.args[1]
            self.assertFalse(payload["store"])
            for token in [self.p["email"],self.p["phone"],"Kafka private example.","Secret story"]:
                self.assertNotIn(token,payload["input"])
            self.assertNotIn("tools",payload)
            saved=self.c.get(self.path).json()
            cards=saved["interview"]["cards"]
            self.assertEqual(4,len(cards))
            self.assertIn(saved["variant"]["highlights"][0]["text"],cards[0]["evidence"])
            read.return_value=fake_interview(1000)
            self.assertEqual(502,self.generate("interview").status_code)
            self.assertEqual(cards,self.c.get(self.path).json()["interview"]["cards"])
        self.c.put(self.path+"/variant",json={"key":"ai"})
        stale=self.c.get(self.path).json()
        self.assertTrue(stale["old_interview"])
        self.assertFalse(stale["interview"])
        self.c.request("DELETE",self.path+"/study/interview",json={})
        self.assertFalse(self.c.get(self.path).json()["old_interview"])
