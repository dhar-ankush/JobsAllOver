"""One owned thread per Chromium session. Only scan, apply a checked subset, and close."""
import queue
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit
from .portals import same_application

SCRIPT=(Path(__file__).parent/"web"/"fill.js").read_text(encoding="utf-8")
IDLE_SECONDS=30*60
STALE="The form or destination changed. Check the employer page and scan again."


class Browser:
    def __init__(self,target):
        self.target=target
        self.inbox=queue.Queue()
        self.finished=threading.Event()
        self.stopping=threading.Event()
        self.started=queue.Queue(maxsize=1)
        self.thread=threading.Thread(target=self._run,daemon=True,name="JobPilot browser")
        self.thread.start()
        try:
            error=self.started.get(timeout=45)
        except queue.Empty:
            self.close()
            raise ValueError("Opening the portal timed out. Check Setup-Browser.cmd.") from None
        if error:
            raise ValueError(error)

    def send(self,op,data=None):
        if self.finished.is_set() or self.stopping.is_set():
            raise ValueError("The application window is closed. Reopen it to continue.")
        reply=queue.Queue(maxsize=1)
        self.inbox.put((op,data,reply))
        end=time.monotonic()+12
        while time.monotonic()<end:
            try:
                ok,result=reply.get(timeout=.2)
            except queue.Empty:
                if self.finished.is_set():
                    break
                continue
            if not ok:
                raise ValueError(result)
            return result
        self.close()
        raise ValueError("The window stopped responding. Review the employer form before trying again.")

    def close(self):
        self.stopping.set()

    def _run(self):
        opened=False
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=False,timeout=17000)
                ctx=browser.new_context(service_workers="block",accept_downloads=False)
                page=ctx.new_page()
                def restrict(route):
                    url=urlsplit(route.request.url)
                    host=(url.hostname or "").lower().strip(".")
                    if host=="linkedin.com" or host.endswith(".linkedin.com") or host=="localhost" or host=="::1" or host.startswith("127."):
                        route.abort()
                    else:
                        route.continue_()
                ctx.route("**/*",restrict)
                page.goto(self.target,wait_until="domcontentloaded",timeout=21000)
                self.started.put(None)
                opened=True
                self._work(browser,page)
                browser.close()
        except Exception:
            if not opened:
                self.started.put("The portal could not open. Run Setup-Browser.cmd, check the job link and try again.")
        finally:
            self.finished.set()

    def _work(self,browser,page):
        capture=None
        last=time.monotonic()
        while browser.is_connected() and not page.is_closed() and not self.stopping.is_set():
            if time.monotonic()-last>IDLE_SECONDS:
                return
            try:
                op,data,reply=self.inbox.get_nowait()
            except queue.Empty:
                page.wait_for_timeout(180)
                continue
            last=time.monotonic()
            try:
                if not same_application(self.target,page.url):
                    raise ValueError("This address is outside the approved posting. Complete it manually or return to the original form.")
                if op=="scan":
                    if capture:
                        try:
                            capture.dispose()
                        except Exception:
                            pass
                    address=page.url
                    capture=page.evaluate_handle("("+SCRIPT+")",address)
                    fields=capture.evaluate("x=>x.fields")
                    if not same_application(self.target,page.url) or page.url!=address:
                        raise ValueError(STALE)
                    # Avoid displaying query parameters and fragments that can contain tracking data.
                    result=(address.split("?")[0].split("#")[0],fields)
                elif op=="fill" and capture:
                    if not capture.evaluate("x=>x.intact()"):
                        raise ValueError(STALE)
                    result=capture.evaluate("(x,writes)=>x.apply(writes)",data)
                    capture.dispose()
                    capture=None
                else:
                    raise ValueError(STALE)
                reply.put((True,result))
            except ValueError as ex:
                reply.put((False,str(ex)))
            except Exception:
                reply.put((False,STALE+" Some fields may have changed. Inspect them first."))
            finally:
                # Release command data (including the selected file bytes) between scans.
                data=None


def launch(target):
    return Browser(target)
