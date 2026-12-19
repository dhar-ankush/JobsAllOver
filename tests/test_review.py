"""Offline review, session, field selection and provider contract tests for 1.4."""
from io import BytesIO
from pathlib import Path
import base64
import json
import os
import tempfile
from threading import Event
from unittest import TestCase
from unittest.mock import patch

from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfReader
from jobpilot.app import app
from jobpilot import career,formplan,review
from jobpilot.domain import Profile,assist_url,canonical,channel
from jobpilot.formplan import Control
from jobpilot.portals import same_application

ROOT=Path(__file__).resolve().parents[1]
P=Profile.model_validate_json((ROOT/"examples/profile.json").read_text())
GUID="4327395a-8e63-4572-9dfe-80671b03439e"
GH="https://job-boards.eu.greenhouse.io/bank/jobs/34567"
QUESTION="Describe a Kafka project."
ANSWER="I built a replayable Kafka service."
ROLE=dict(company="Sample Bank",title="Kafka Engineer",url=GH,location="Berlin",questions=QUESTION,
          description="Java and Kafka experience is mandatory for the backend team. We offer visa support.")
META={"company":ROLE["company"],"variant":{"name":"Kafka specialist"},"letter":"Cover letter","custom":True,"answers":{}}


def control(label,kind="text",**kwargs):
    return {"label":label,"kind":kind,**kwargs}


def plan(raw,p=P,approved=None):
    return formplan.review([Control.model_validate(x) for x in raw],p,META,approved or [])


class URLTests(TestCase):
    def test_posting_routes(self):
        for url,kind,suffix in [
            (GH,"Greenhouse",""),("https://boards.greenhouse.io/acme/jobs/22","Greenhouse",""),
            ("https://jobs.lever.co/acme/"+GUID,"Lever","/apply"),
            ("https://jobs.eu.lever.co/acme/"+GUID,"Lever","/apply"),
            ("https://jobs.ashbyhq.com/Acme/"+GUID,"Ashby","/application"),
            ("https://apply.workable.com/acme/j/FB8BD74FC1","Workable","/apply"),
            ("https://jobs.smartrecruiters.com/Company/7450000111111-job-title","SmartRecruiters",""),
            ("https://jobs.smartrecruiters.com/oneclick-ui/company/Company/publication/"+GUID,"SmartRecruiters","")]:
            with self.subTest(url=url):
                target=assist_url(url)
                self.assertEqual(url+suffix,target)
                self.assertEqual(kind,channel(url))
                self.assertTrue(same_application(target,target))
                self.assertTrue(same_application(target,target+"/step/2?lang=de"))
                self.assertTrue(same_application(target,url+"?page=2#documents"))
                self.assertFalse(same_application(target,url+"/other"))
                self.assertFalse(same_application(target,url+"?jobId=different"))
                self.assertFalse(same_application(target,url.replace("https:","http:")))
                self.assertFalse(same_application(target,url.replace("acme/","other/")+"/../evil"))

    def test_unsupported_urls(self):
        for url in ("https://www.linkedin.com/jobs/view/123","https://jobs.lever.co.evil.example/team/"+GUID,
                    "https://apply.workable.com/not-a-job","https://jobs.ashbyhq.com/acme","https://jobs.smartrecruiters.com/root/profile",
                    "https://company.example/application"):
            self.assertIsNone(assist_url(url))
        for new in [GH.replace("34567","34568"),GH.replace("bank/","someone/"),
                    "https://linkedin.com/jobs/view/1",GH+"/%2e%2e/other",GH+"?redirect=bad"]:
            self.assertFalse(same_application(GH,new))

    def test_canonical_links(self):
        for base,extension in [("https://apply.workable.com/team/j/FF33DB70","/apply/"),
                                ("https://jobs.ashbyhq.com/team/"+GUID,"/application")]:
            self.assertEqual(base,canonical(base+extension+"?utm_source=mail"))


class MatchingTests(TestCase):
    def test_bilingual_labels(self):
        controls=[control("Vorname *"),control("Family name"),control("E-Mail-Adresse","email"),
                  control("Office extension", "tel",name="phone"),control("Aktueller Wohnort")]
        r=plan(controls)
        self.assertEqual(["Alex","Morgan",P.email,"",P.location],[x["value"] for x in r])
        self.assertEqual("manual",r[3]["category"])
        self.assertEqual(P.phone,plan([control("Telefonnummer","tel")])[0]["value"])

    def test_identifier_and_name_ambiguity(self):
        self.assertEqual("Morgan",plan([control("",name="lastName")])[0]["value"])
        self.assertEqual("Alex",plan([control("",autocomplete="given-name")])[0]["value"])
        self.assertEqual("",plan([control("First name",name="last_name")])[0]["value"])
        p=P.model_copy(update={"name":"Alex Rose Morgan"})
        self.assertEqual(["","","Alex Rose Morgan"],[r["value"] for r in plan([control("First name"),control("Last name"),control("Full name")],p)])

    def test_protected_and_ambiguous_fields(self):
        inputs=[control("Salary",name="email"),control("Contact","checkbox"),control("Age","number"),
                control("Visa sponsorship","textarea"),control("Emergency contact name",name="name"),
                control("Your current employer",name="name"),control("Email","email",blocked=True),
                control("Name",occupied=True),control("Email",maxlength=3),control("Password","password"),
                control("Lebenslauf","file",accept=".odt"),control("Medical information","textarea"),
                control("Current salary","tel",autocomplete="tel"),control("Ich stimme zu","checkbox"),
                control("Current location","select"),control("Portfolio","file"),control("Gender","radio")]
        for r in plan(inputs):
            self.assertEqual("manual",r["category"],r)
            self.assertEqual("",r["value"])
        self.assertTrue(all(x["category"]=="manual" for x in plan([control("Email"),control("E-Mail")])))

    def test_document_selection(self):
        r=plan([control("Lebenslauf","file",accept=".docx,application/pdf"),control("Anschreiben","file",accept=".docx"),
                control("Cover letter","textarea"),control("Photo","file")])
        self.assertEqual(["Resume.pdf","Cover_Letter.docx",META["letter"],""],[x["value"] for x in r])
        self.assertEqual("manual",r[-1]["category"])
        self.assertEqual("docx",formplan.pick_format(formplan.MIMES["docx"]))
        self.assertIsNone(formplan.pick_format("application/zip,.doc"))

    def test_explicit_formats_must_also_match_the_upload_control(self):
        for label,accepted,expected in [
            ("Résumé / CV (.pdf or .docx)",".docx","Resume.docx"),
            ("Lebenslauf (PDF)",".docx",""),
            ("Cover letter (.docx)","","Cover_Letter.docx"),
            ("Other files (PDF)",".pdf","")]:
            with self.subTest(label=label):
                self.assertEqual(expected,plan([control(label,"file",accept=accepted)])[0]["value"])

    def test_exact_vs_similar(self):
        approved=[dict(id=1,current=True,scope="*",question=QUESTION,question_key=career.question_key(QUESTION),answer=ANSWER)]
        r=plan([control("Describe a Kafka project? *","textarea"),control("Describe your Kafka integration project","textarea")],approved=approved)
        self.assertEqual(ANSWER,r[0]["value"])
        self.assertEqual("manual",r[1]["category"])
        self.assertEqual(ANSWER,r[1]["suggestions"][0]["answer"])
        for changes in [{"scope":"someone else"},{"current":False}]:
            self.assertEqual("manual",plan([control(QUESTION,"textarea")],approved=[{**approved[0],**changes}])[0]["category"])



    def test_local_override_wins_across_punctuation(self):
        choice=dict(id=2,current=True,scope="*",question=QUESTION,question_key=career.question_key(QUESTION),answer=ANSWER)
        meta={**META,"answers":{QUESTION:"My tailored job answer."}}
        row=formplan.review([Control(label="Describe a Kafka project? *",kind="textarea")],P,meta,[choice])[0]
        self.assertEqual("manual",row["category"])
        self.assertIn("differs",row["reason"])
        self.assertFalse(row["importable"])


class PortalDouble:
    def __init__(self):
        self.finished=Event()
        self.fields=[control("Name"),control("Email","email"),control("Salary")]
        self.commands=[]
    def send(self,action,payload=None):
        self.commands.append((action,payload))
        if action=="scan":
            return GH,self.fields
        return {"changed":[r["index"] for r in payload],"skipped":[]}
    def close(self):
        self.finished.set()


class ReviewFlow(TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env=patch.dict(os.environ,{"JOBPILOT_HOME":tmp.name})
        env.start()
        self.addCleanup(env.stop)
        self.c=TestClient(app,base_url="http://127.0.0.1:8765",headers={"X-JobPilot":"local"})
        self.addCleanup(self.c.close)
        self.driver=PortalDouble()
        launch=patch("jobpilot.review.assist.launch",return_value=self.driver)
        self.launch=launch.start()
        self.addCleanup(launch.stop)
        for mode in ("live","demo"):
            review.finish(mode)
            self.addCleanup(review.finish,mode)
        self.assertEqual(200,self.c.put("/api/live/profile",json=P.model_dump()).status_code)
        self.c.post("/api/live/jobs",json=ROLE)
        self.job="/api/live/jobs/1"
        self.base=self.job+"/review/"
        self.session=""

    def post(self,action,expect=200,**kw):
        body={} if action=="start" else {"session":self.session}
        r=self.c.post(self.base+action,json={**body,**kw})
        self.assertEqual(expect,r.status_code,r.text[:400])
        return r.json()

    def start(self):
        self.session=self.post("start",confirmed=True,destination=GH)["session"]

    def submit(self,token,selected,expect=200,**extra):
        return self.post("fill",expect,revision=token,selected=selected,confirmed=True,**extra)

    def test_open_scan_no_values_and_fill_subset(self):
        self.start()
        self.launch.assert_called_once_with(GH)
        self.assertFalse(self.driver.commands)
        view=self.post("scan")
        self.assertEqual([("scan",None)],self.driver.commands)
        r=self.submit(view["revision"],[1])
        self.assertEqual([1],r["changed"])
        self.assertEqual([{"index":1,"text":P.email}],self.driver.commands[1][1])
        self.submit(view["revision"],[0],400)
        self.assertEqual(2,len(self.driver.commands))
        d=self.c.get(self.job).json()
        self.assertEqual("Inbox",d["status"])
        self.assertNotIn(P.email,str(d["history"]))
        self.post("close")
        self.assertTrue(self.driver.finished.is_set())
        self.post("scan",400)

    def test_isolated_sessions_and_cross_job_rejection(self):
        self.start()
        self.post("start",400,confirmed=True,destination=GH)
        self.post("scan",400,session="wrong-key-is-long-enough")
        self.post("scan",400,controls=[])
        self.assertEqual(400,self.c.post("/api/demo/jobs/1/review/scan",json={"session":self.session,"controls":[]}).status_code)
        self.assertEqual(400,self.c.post("/api/live/jobs/44/review/scan",json={"session":self.session}).status_code)
        self.assertEqual(422,self.c.post(self.base+"fill",json={"session":self.session,"values":{"email":"fake"}}).status_code)
        self.assertFalse(self.driver.commands)

    def test_invalid_stale_and_unconfirmed_approvals(self):
        self.start()
        before=self.post("scan")["revision"]
        after=self.post("scan")["revision"]
        self.submit(before,[0],400)
        self.post("fill",400,confirmed=False,revision=after,selected=[0])
        for selected in ([2],[1,1],[10],[-1]):
            self.submit(self.post("scan")["revision"],selected,400)
        snap=self.post("scan")
        with patch("jobpilot.review.REVIEW_SECONDS",-1):
            self.submit(snap["revision"],[0],400)
        self.assertFalse(any(a=="fill" for a,_ in self.driver.commands))

    def test_profile_change_and_applied_state_block_fill(self):
        self.start()
        token=self.post("scan")["revision"]
        self.c.put("/api/live/profile",json={**P.model_dump(),"phone":"new phone"})
        self.submit(token,[0],400)
        token=self.post("scan")["revision"]
        self.c.post(self.job+"/status",json={"status":"Applied","confirmed":True})
        self.submit(token,[0],400)
        self.assertFalse(any(a=="fill" for a,_ in self.driver.commands))

    def test_revocation_blocks_screening_write(self):
        self.driver.fields=[control(QUESTION,"textarea")]
        self.c.post(self.job+"/approve",json={"question":QUESTION,"answer":ANSWER,"confirmed":True})
        self.start()
        snap=self.post("scan")
        self.assertEqual(ANSWER,snap["rows"][0]["value"])
        self.c.request("DELETE","/api/live/approved/1",json={})
        self.submit(snap["revision"],[0],400)
        self.assertEqual("manual",self.post("scan")["rows"][0]["category"])

    def test_import_approve_rescan_fill(self):
        self.start()
        question="Describe a recent delivery challenge."
        self.driver.fields=[control(question,"textarea"),control("Expected salary?"),control(QUESTION,"textarea")]
        plan=self.post("scan")
        first=plan["revision"]
        self.assertEqual([0],[r["index"] for r in plan["rows"] if r.get("importable")])
        self.post("questions",400,revision=first,selected=[1],confirmed=True)
        rev=self.post("scan")["revision"]
        result=self.post("questions",revision=rev,selected=[0],confirmed=True)
        self.assertEqual(1,result["added"])
        self.assertTrue(all(k=="scan" for k,_ in self.driver.commands))
        self.submit(rev,[0],400)
        updated=self.c.get(self.job).json()
        self.assertIn(question,updated["answers"])
        self.assertNotIn("Expected salary?",updated["questions"])
        self.assertEqual(200,self.c.post(self.job+"/approve",json={"confirmed":True,"question":question,"answer":ANSWER}).status_code)
        scan=self.post("scan")
        self.assertEqual("answer",scan["rows"][0]["category"])
        self.submit(scan["revision"],[0])
        self.assertEqual([{"index":0,"text":ANSWER}],self.driver.commands[-1][1])

    def test_multipage_documents_exact_consent(self):
        self.start()
        self.submit(self.post("scan")["revision"],[0])
        self.driver.fields=[control("CV","file"),control("Cover letter","file",accept=".docx"),control("Transcript","file")]
        second=self.post("scan")
        self.assertEqual(2,second["scan"])
        self.submit(second["revision"],[0,1],400,documents=[0])
        self.submit(self.post("scan")["revision"],[0,2],400,documents=[0])
        self.submit(self.post("scan")["revision"],[0,1],documents=[0,1])
        payload=self.driver.commands[-1][1]
        self.assertEqual(["Resume.pdf","Cover_Letter.docx"],[x["file"]["name"] for x in payload])
        resume=PdfReader(BytesIO(base64.b64decode(payload[0]["file"]["data"]))).pages[0].extract_text()
        self.assertIn("Kafka & Event-Driven",resume)
        self.assertNotIn("PRIVATE",resume)
        letter=Document(BytesIO(base64.b64decode(payload[1]["file"]["data"])))
        self.assertIn("Sample Bank","\n".join(p.text for p in letter.paragraphs))
        self.assertEqual("Inbox",self.c.get(self.job).json()["status"])

    def test_wrong_destination_linkedin_and_duplicate(self):
        self.post("start",400,confirmed=True,destination="https://www.linkedin.com/jobs/view/1")
        self.post("start",400,confirmed=True,destination=GH.replace("bank","bank2"))
        self.c.post("/api/live/jobs",json={**ROLE,"url":"https://www.linkedin.com/jobs/view/1"})
        self.assertEqual(400,self.c.post("/api/live/jobs/2/review/start",json={"confirmed":True,"destination":"https://www.linkedin.com/jobs/view/1"}).status_code)
        self.c.post("/api/live/jobs/2/status",json={"status":"Applied","confirmed":True})
        self.post("start",400,confirmed=True,destination=GH)
        self.launch.assert_not_called()

    def test_local_practice_uses_no_browser_or_real_profile(self):
        self.base="/api/demo/jobs/1/review/"
        self.start()
        for step,fields,selection,docs in [(1,[control("Vorname"),control("Email")],[0,1],[]),
                                          (2,[control("Resume","file"),control("Cover letter","file")],[0],[0]),
                                          (3,[control("Salary"),control("Visa sponsorship")],[],[])]:
            result=self.post("scan",controls=fields,step=step)
            if selection:
                payload=self.submit(result["revision"],selection,documents=docs)
                self.assertEqual(len(selection),len(payload["practice"]))
            else:
                self.assertTrue(all(r["category"]=="manual" for r in result["rows"]))
        self.launch.assert_not_called()
        self.assertEqual("Inbox",self.c.get(self.job).json()["status"])


class DriverCommands(TestCase):
    """Exercise the actual Chromium worker loop with local queue and page doubles."""
    def execute(self,commands,urls,changed=False):
        import queue
        from unittest.mock import Mock
        from jobpilot import assist
        window=object.__new__(assist.Browser)
        window.inbox=queue.Queue()
        window.stopping=Event()
        window.target=GH
        driver=Mock()
        driver.is_connected.return_value=True
        page=Mock()
        page.url=urls[0]
        cursor=iter(urls)
        def closed():
            page.url=next(cursor,None)
            return page.url is None
        page.is_closed.side_effect=closed
        capture=page.evaluate_handle.return_value
        def evaluate(expr,*args):
            if expr=="x=>x.fields":
                return [control("Email","email")]
            if expr=="x=>x.intact()":
                return not changed
            if "x.apply" in expr:
                self.assertEqual([{"index":0,"text":P.email}],args[0])
                return {"changed":[0],"skipped":[]}
            self.fail("Unknown page command")
        capture.evaluate.side_effect=evaluate
        replies=[]
        for op in commands:
            reply=queue.Queue()
            replies.append(reply)
            window.inbox.put((op,[{"index":0,"text":P.email}] if op=="fill" else None,reply))
        window._work(driver,page)
        return [q.get_nowait() for q in replies],capture

    def test_scan_fill_and_refuse_repeat(self):
        url=GH+"/step/2?lang=de#contact"
        result,capture=self.execute(["scan","fill","fill"],[url]*3)
        self.assertEqual([True,True,False],[ok for ok,_ in result])
        self.assertEqual(GH+"/step/2",result[0][1][0])
        self.assertEqual([0],result[1][1]["changed"])
        capture.dispose.assert_called_once()

    def test_changed_form_or_posting_blocks_delivery(self):
        for url,changed in [(GH,True),(GH+"1",False),("https://www.linkedin.com/jobs/view/2",False)]:
            with self.subTest(url=url):
                result,capture=self.execute(["scan","fill"],[GH,url],changed)
                self.assertTrue(result[0][0])
                self.assertFalse(result[1][0])
                self.assertFalse(any(len(call.args)>1 for call in capture.evaluate.call_args_list))
