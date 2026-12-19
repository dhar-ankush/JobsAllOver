"""End-to-end project tests. All data lives in a temporary folder; no remote pages."""
import os
import sys
from pathlib import Path

import tempfile
import subprocess
import unittest

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None

ROOT = Path(__file__).resolve().parent.parent


@unittest.skipUnless(sync_playwright, "Optional browser tests require Playwright")
class BrowserFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.proc = subprocess.Popen([sys.executable,"-m","jobpilot","--no-browser","--port","0"],
                                    cwd=ROOT, env={**os.environ,"JOBPILOT_HOME":cls.temp.name},
                                    stdout=subprocess.PIPE, text=True)
        cls.addClassCleanup(cls.stop)
        cls.host = cls.proc.stdout.readline().split(" at ")[1].split()[0]
        cls.pw = sync_playwright().start()
        cls.addClassCleanup(cls.pw.stop)
        cls.browser = cls.pw.chromium.launch(headless=True)
        cls.addClassCleanup(cls.browser.close)

    @classmethod
    def stop(cls):
        cls.proc.terminate()
        cls.proc.wait(timeout=10)
        cls.proc.stdout.close()

    def setUp(self):
        self.page=self.browser.new_page(viewport={"width":1440,"height":950})
        self.addCleanup(self.page.close)
        self.page.set_default_timeout(4400)
        self.errors=[]
        self.offsite=[]
        self.page.on("pageerror",lambda exc:self.errors.append(str(exc)))
        def guard(route):
            if route.request.url.startswith(self.host):
                route.continue_()
            else:
                self.offsite.append(route.request.url)
                route.abort()
        self.page.route("**/*",guard)
        self.page.on("dialog",lambda dialog:dialog.accept())
        self.page.goto(self.host)
        self.click("Opportunities")
        self.page.wait_for_selector(".job")
        self.page.wait_for_selector("#detail h2")

    def tearDown(self):
        self.assertEqual([],self.errors)
        self.assertEqual([],self.offsite)

    def click(self,name):
        self.page.get_by_role("button",name=name,exact=True).first.click()

    def snap(self,name):
        if os.environ.get("TEST_SCREENSHOTS"):
            self.page.screenshot(path=str(Path(os.environ["TEST_SCREENSHOTS"]) / (name + ".png")), full_page=True)

    def test_daily_queue(self):
        self.click("Daily queue")
        self.click("Prepare saved jobs")
        expect(self.page.locator("#batchZip")).to_be_visible()
        with self.page.expect_download() as data:
            self.page.locator("#batchZip").click()
        from zipfile import ZipFile
        with ZipFile(data.value.path()) as archive:
            self.assertEqual(13,len(archive.namelist()))
        self.click("Opportunities")

    def test_demo(self):
        p=self.page
        p.locator('[data-id="1"]').click()
        expect(p.locator("#detail h2")).to_have_text("Senior Backend Engineer")
        self.snap("desktop")
        self.click("Application kit")
        with p.expect_download() as download:
            p.get_by_text("PDF", exact=True).first.click()
        self.assertTrue(download.value.path().read_bytes().startswith(b"%PDF"))
        self.click("Try practice form")
        expect(p.locator('#rv-form [name="email"]')).to_have_value("")
        self.click("Select contact details")
        p.locator("#rv-approval").check()
        self.click("Fill selected fields")
        expect(p.locator('#rv-form [name="email"]')).to_have_value("alex@example.invalid")
        expect(p.locator('#rv-form [name="location"]')).to_have_value("Already entered")
        self.click("Next practice page")
        p.get_by_label("Attach Resume.pdf").check()
        p.locator("#rv-approval").check()
        self.click("Fill selected fields")
        expect(p.locator('#rv-preview')).to_contain_text("1 field filled")
        self.assertEqual("Resume.pdf",p.locator('input[name="resume"]').evaluate("el=>el.files[0].name"))
        self.assertEqual(0,p.locator('input[name="coverLetter"]').evaluate("el=>el.files.length"))
        self.click("Next practice page")
        expect(p.locator('#rv-form [name="salary"]')).to_have_value("")
        expect(p.locator('#rv-form [name="agreement"]')).not_to_be_checked()
        self.click("Record practice application")
        expect(p.locator("#detail")).to_contain_text("Practice receipt")
        self.click("Use my profile")
        expect(p.locator("#sidebar")).to_contain_text("Local workspace")
        expect(p.locator("body")).not_to_contain_text("Northstar Pay")

    def test_followups(self):
        p=self.page
        self.click("Follow-ups")
        self.click("Load sample emails")
        card=p.locator(".follow-card").filter(has_text="Blue Peak")
        expect(card).to_contain_text("Suggested job")
        card.get_by_role("button",name="Review item").click()
        p.locator("#modal select[name=state]").select_option("Planned")
        self.click("Save next step")
        expect(card).to_contain_text("Planned")
        card.get_by_role("button",name="Mark done").click()
        expect(card).to_have_count(0)
        self.click("Archive · 1")
        expect(card).to_contain_text("Done")
        expect(card).to_contain_text("Applied")

    def test_library_and_interview(self):
        p=self.page
        self.click("Career library")
        p.get_by_label("Search career library").fill("kafka")
        expect(p.locator("#shelf-items")).to_contain_text("Kafka")
        self.click("Résumés")
        expect(p.locator(".evidence")).to_have_count(5)
        self.click("Opportunities")
        self.click("Application kit")
        self.click("Change")
        p.locator('input[value="cloud"]').check()
        self.click("Apply focus")
        expect(p.locator(".focus-panel")).to_contain_text("Cloud & Microservices Architect")
        self.click("Interview")
        self.click("Add source notes")
        p.locator('dialog textarea').fill("Test local company note")
        self.click("Save notes")
        expect(p.locator(".interview")).to_contain_text("Test local company note")

    def test_live(self):
        p=self.page
        self.click("Use my profile")
        self.click("Review profile")
        for k,v in dict(name="Sample Engineer", email="sample@example.invalid", headline="Engineer",
                        skills="Java, Kafka",summary="Backend engineer.",experience="Company\n- Built APIs.").items():
            p.locator(f'[name="{k}"]').fill(v)
        p.locator('[name="verified"]').check()
        self.click("Save profile")
        self.click("Add job")
        for k,v in dict(url="https://www.linkedin.com/jobs/view/1234567?trk=alerts",
                        title="Senior Java Engineer",company="Demo Systems",location="Berlin",
                        description="Build Java and Kafka payment services. We cannot sponsor visas.").items():
            p.locator(f'dialog [name="{k}"]').fill(v)
        p.locator('dialog [type="submit"]').click()
        expect(p.locator('#detail')).to_contain_text("Sponsorship conflicts")
        self.click("Application kit")
        p.locator('#letter').fill("Reviewed draft")
        p.locator('.response').last.fill("30 days")
        self.click("Save changes")
        expect(p.locator('#detail')).to_contain_text("saved copy")
        expect(p.locator('#detail')).to_contain_text("Manual application review")
        self.click("Mark applied")
        expect(p.locator('#stage')).to_have_value("Applied")
        self.click("Applications")
        expect(p.locator('#detail h2')).to_have_text("Senior Java Engineer")
        self.click("Activity")
        p.locator("#notes").fill("Follow up Tuesday")
        self.click("Save notes")
        expect(p.locator("#detail")).to_contain_text("Saved drafts")
        self.click("Opportunities")
        self.click("Import")
        p.locator('[type="file"]').set_input_files(ROOT/"examples"/"alerts.eml")
        p.locator('dialog [type="submit"]').click()
        expect(p.locator('.job')).to_have_count(2)
        self.click("Sources")
        self.click("Add board")
        p.locator('.feed [name="token"]').last.fill('example')
        p.locator('.feed [name="company"]').last.fill('Example')
        self.click("Save sources")
        expect(p.locator("#toast")).to_contain_text("Saved.")
        p.reload()
        self.click("Sources")
        expect(p.locator('.feed')).to_have_count(5)

    def test_today(self):
        p=self.page
        self.click("Today")
        expect(p.locator(".plan-heading")).to_be_visible()
        self.click("Employers")
        expect(p.locator(".employer-grid")).to_contain_text("Northstar Pay")
        self.click("Results")
        expect(p.locator(".plan-columns")).to_contain_text("Application outcomes")
        self.click("Plan")
        self.click("Run demo workflow")
        expect(p.locator(".plan-role").filter(has_text="Last workflow")).to_contain_text("Private files")
        self.click("Inspect fit")
        expect(p.locator(".insight")).to_contain_text("Résumé evidence")

    def test_mobile(self):
        p=self.page
        p.set_viewport_size({"width":390,"height":844})
        self.snap("mobile")
        for text in ["Application kit","Activity","Profile","Sources"]:
            self.click(text)
            self.assertFalse(p.evaluate("document.documentElement.scrollWidth > innerWidth"),text)

    def test_autofill_boundaries(self):
        p=self.page
        p.set_content("""<form><input name="name"><input name="email" type="email">
        <input name="phone" value="existing"><input type="checkbox">
        <input type="file" name="resume"><button type="submit">Never submit</button></form>""")
        script="("+(ROOT/"jobpilot/web/fill.js").read_text()+")"
        snapshot=p.evaluate_handle(script,self.host)
        self.assertTrue(snapshot.evaluate("s=>s.intact()"))
        self.assertTrue(snapshot.evaluate("s=>s.fields[2].occupied"))
        p.locator('[name="email"]').fill("changed@example.invalid")
        self.assertFalse(snapshot.evaluate("s=>s.intact()"))
        snapshot=p.evaluate_handle(script,self.host)
        result=snapshot.evaluate("(s,w)=>s.apply(w)",[{"index":0,"text":"Alex"},{"index":4,"file":{"name":"Resume.pdf","mime":"application/pdf","data":"SGVsbG8="}}])
        self.assertEqual([0,4],result["changed"])
        expect(p.locator('[name="phone"]')).to_have_value("existing")
        expect(p.locator('[type="checkbox"]')).not_to_be_checked()
        self.assertEqual("Resume.pdf",p.locator('[type="file"]').evaluate("el=>el.files[0].name"))
        self.assertFalse(snapshot.evaluate("s=>s.intact()"))
