import base64, io, json, os, tempfile, threading, unittest, urllib.request, urllib.error, wave
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import patch
import ai, delivery, server
from test_v6 import MED

class V7(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.dbpatch=patch.object(server,'DB',Path(self.tmp.name)/'test.db'); self.dbpatch.start();self.addCleanup(self.dbpatch.stop)
        self.env=patch.dict(os.environ,{'WHATSAPP_LIVE':'0','MEDEAR_OPERATOR_PASSWORD':'','MEDEAR_PUBLIC_URL':''});self.env.start();self.addCleanup(self.env.stop)
        self.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        self.t=threading.Thread(target=self.http.serve_forever,daemon=True);self.t.start();self.addCleanup(self.stop)
    def stop(self):self.http.shutdown();self.http.server_close();self.t.join()
    def req(self,path,data,auth=False):
        headers={'Content-Type':'application/json'}
        if auth:headers['Authorization']='Basic '+base64.b64encode(b'medear:test-password').decode()
        r=urllib.request.Request(f'http://127.0.0.1:{self.http.server_port}/api/{path}',data=json.dumps(data).encode(),headers=headers)
        with urllib.request.urlopen(r) as f:return json.load(f)
    def approve(self):
        d={'patientId':'p1','summary':{'complaints':'Fever','diagnosis':'Not established','followup':''},'medications':[MED],'language':'en-IN','demo':True}
        v=self.req('voice-preview',d)
        return self.req('approve',{**d,'voiceToken':v['token'],'voiceLanguage':'en-IN','voiceReviewed':True,'reviewed':True})
    def test_portal_summary_pdf_and_revoke(self):
        v=self.approve();t={'token':v['portalToken']}
        self.assertEqual(self.req('patient-view',t)['summary']['diagnosis'],'Not established')
        self.assertTrue(base64.b64decode(self.req('patient-pdf',t)['pdf']).startswith(b'%PDF'))
        self.assertTrue(base64.b64decode(self.req('prescription-pdf',{'id':v['id']})['pdf']).startswith(b'%PDF'))
        self.req('revoke',{'id':v['id']})
        with self.assertRaises(urllib.error.HTTPError):self.req('patient-pdf',t)
    def test_demo_does_not_send(self):
        v=self.approve()
        with patch.object(delivery,'send') as send:
            r=self.req('whatsapp-send',{'id':v['id'],'consent':True,'verified':True})
            self.assertEqual(r['parts'],['voice','pdf','link']);self.assertEqual(r['mode'],'demo');send.assert_not_called()
    def test_approval_consent_expiry(self):
        v=self.approve()
        with self.assertRaises(urllib.error.HTTPError):self.req('whatsapp-send',{'id':v['id'],'verified':True})
        v['approvedAt']=(datetime.now(timezone.utc)-timedelta(days=8)).isoformat()
        self.assertFalse(delivery.valid_visit(v))
        with server.db() as c:c.execute('UPDATE visits SET body=? WHERE id=?',(json.dumps(v),v['id']))
        with self.assertRaises(urllib.error.HTTPError):self.req('patient-pdf',{'token':v['portalToken']})
    def test_live_gate_and_duplicate(self):
        v=self.approve();cfg={'WHATSAPP_LIVE':'1','MEDEAR_OPERATOR_PASSWORD':'test-password','WHATSAPP_TOKEN':'fake','WHATSAPP_PHONE_NUMBER_ID':'123','WHATSAPP_GRAPH_VERSION':'v25.0','WHATSAPP_TEST_RECIPIENT':'919876543210','MEDEAR_PUBLIC_URL':'https://example.com'}
        with patch.dict(os.environ,cfg),patch.object(ai,'key',return_value='test'),patch.object(ai,'voice',return_value={'audio':base64.b64encode(b'wav').decode()}),patch.object(delivery,'send',side_effect=lambda v,p,phone,wav,progress:[progress(k,'mock-'+k) for k in ('voice','pdf','link')]) as send:
            d={'id':v['id'],'consent':True,'verified':True,'windowConfirmed':True,'phone':'+91 9876543210'}
            with self.assertRaises(urllib.error.HTTPError):self.req('whatsapp-send',d)
            with self.assertRaises(urllib.error.HTTPError):self.req('whatsapp-send',{**d,'phone':'+91 1111111111'},True)
            with self.assertRaises(urllib.error.HTTPError):self.req('whatsapp-send',{**d,'windowConfirmed':False},True)
            self.assertEqual(self.req('whatsapp-send',d,True)['status'],'accepted')
            with self.assertRaises(urllib.error.HTTPError):self.req('whatsapp-send',d,True)
            send.assert_called_once()
    def test_opus_and_meta_payload(self):
        import shutil
        if not shutil.which('ffmpeg'):self.skipTest('FFmpeg unavailable')
        buf=io.BytesIO()
        with wave.open(buf,'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(16000);w.writeframes(b'\x00\x00'*16000)
        v=self.approve();steps=[]
        with patch.dict(os.environ,{'MEDEAR_PUBLIC_URL':'https://example.com'}),patch.object(delivery,'upload',side_effect=['a','b']) as upload,patch.object(delivery,'message',side_effect=['m1','m2','m3']) as msg:
            delivery.send(v,server.PATIENTS[0],'919876543210',buf.getvalue(),lambda *a:steps.append(a))
            self.assertTrue(upload.call_args_list[0].args[0].startswith(b'OggS'))
            self.assertTrue(upload.call_args_list[1].args[0].startswith(b'%PDF'))
            self.assertEqual(msg.call_args_list[0].args[2],{'id':'a','voice':True})
            self.assertIn(v['portalToken'],msg.call_args_list[2].args[2]['body'])
            self.assertEqual(len(steps),3)
