from unittest import TestCase
from unittest.mock import patch
import os
import tempfile
from fastapi.testclient import TestClient
from jobpilot.app import app
from jobpilot.followups import detect,match
from jobpilot.domain import Job

D="/api/demo/followups"
L="/api/live/followups"

class FollowTests(TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env=patch.dict(os.environ,{"JOBPILOT_HOME":tmp.name})
        env.start()
        self.addCleanup(env.stop)
        self.c=TestClient(app,base_url="http://127.0.0.1:8765",headers={"X-JobPilot":"local"})
        self.addCleanup(self.c.close)

    def test_classify(self):
        kind,d=detect("Vorstellungsgespräch 19.12.2026")
        self.assertEqual((kind,str(d)),("Interview","2026-12-19"))
        self.assertEqual(detect('Absage nach Interview')[0],"Decision")
        self.assertEqual(detect('Interview 2026-12-20 or 2026-12-22')[1],None)
        self.assertIsNone(detect('2026-02-31')[1])
        self.assertEqual(detect('Your offer letter')[0],"Offer")

    def test_ambiguous(self):
        jobs=[(i,Job(title=t,company="Sample Bank",url="https://example.invalid/jobs/"+str(i)))
              for i,t in enumerate(["Java Lead","Kafka Architect"],1)]
        self.assertIsNone(match("Sample Bank interview",jobs))
        self.assertEqual(match("Java Lead at Sample Bank",jobs),1)
        self.assertIsNone(match("Sample Bankers",jobs))

    @patch("jobpilot.sources.gmail_service")
    def test_isolation(self,svc):
        before=self.c.get('/api/demo/jobs/5').json()
        for n in [3,0]:
            self.assertEqual(self.c.post(D+'/import',json={"confirmed":True}).json()['added'],n)
        rows=self.c.get(D).json()
        self.assertEqual(len(rows),3)
        self.assertEqual({x['suggestion'] for x in rows},{1,2,5})
        self.assertTrue(all(r["job"] is None for r in rows))
        self.assertEqual(self.c.get('/api/demo/jobs/5').json(),before)
        self.assertEqual(self.c.get(L).json(),[])
        svc.assert_not_called()

    @patch("jobpilot.sources.gmail_service")
    def test_metadata_only(self,svc):
        self.assertEqual(self.c.post(L+'/import',json={}).status_code,400)
        svc.assert_not_called()
        m=svc.return_value.users.return_value.messages.return_value
        m.list.return_value.execute.return_value={"messages":[{"id":"private-id"}]}
        m.get.return_value.execute.return_value={"snippet":"no snippet","payload":{"headers":[
          {"name":"Subject","value":"Application received"},{"name":"From","value":"Sample Bank"}]}}
        for n in [1,0]:
            self.assertEqual(self.c.post(L+'/import',json={"confirmed":True}).json()['added'],n)
        self.assertIn('newer_than:10d',m.list.call_args.kwargs["q"])
        self.assertEqual(m.get.call_args.kwargs["format"],"metadata")
        self.assertEqual(m.get.call_args.kwargs["metadataHeaders"],["From","Subject"])
        self.assertFalse(m.modify.called or m.send.called)
        response=self.c.get(L).text
        self.assertNotIn('private-id',response)
        self.assertNotIn('no snippet',response)
        self.assertIn('Receipt',response)

    def create(self):
        payload={"job":1,"subject":"Interview for secret role"}
        for n in [1,0]:
            self.assertEqual(self.c.post(D,json=payload).json()['added'],n)
        return D+'/1'

    def test_plan_and_archive(self):
        path=self.create()
        data={"revision":1,"state":"Planned","job":1}
        self.assertEqual(self.c.put(path,json=data).status_code,400)
        data['due']='2000-02-28'
        self.assertEqual(self.c.put(path,json=data).status_code,200)
        self.assertEqual(self.c.get('/api/demo/state').json()['followups_due'],1)
        self.assertEqual(self.c.put(path,json=data).status_code,400)
        self.assertEqual(self.c.put(path,json={**data,"revision":2,"state":"Done"}).status_code,200)
        self.assertEqual(self.c.get('/api/demo/state').json()['followups_due'],0)
        job=self.c.get('/api/demo/jobs/1').json()
        self.assertEqual(job["status"],"Shortlisted")
        self.assertNotIn('secret role',str(job['history']))
        self.assertEqual(self.c.request('DELETE',path+'?revision=1',json={}).status_code,400)
        self.assertEqual(self.c.request('DELETE',path+'?revision=3',json={}).status_code,200)
        self.assertEqual(self.c.get(D).json(),[])

    def test_stage_confirmation(self):
        path=self.create()
        body={"revision":1,"job":1,"stage":"Interview","state":"Done","expected":"Shortlisted"}
        for extra in [{},{"confirmed":True,"expected":"Inbox"},{"confirmed":True,"state":"Dismissed"}]:
            self.assertEqual(self.c.put(path,json={**body,**extra}).status_code,400)
        self.assertEqual(self.c.get('/api/demo/jobs/1').json()['status'],'Shortlisted')
        self.assertEqual(self.c.put(path,json={**body,"confirmed":True}).status_code,200)
        self.assertEqual(self.c.get('/api/demo/jobs/1').json()['status'],'Interview')

    def test_bad_data(self):
        self.assertEqual(self.c.post(D,json={"subject":"x","job":999}).status_code,400)
        for extra in [{"due":"2026-02-30"},{"subject":" "},{"stage":"Applied"},{"body":"private"}]:
            self.assertEqual(self.c.post(D,json={"subject":"valid",**extra}).status_code,422)
        self.assertEqual(self.c.get(D).json(),[])
