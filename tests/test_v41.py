import unittest, tempfile, threading, urllib.request, urllib.error, json
from pathlib import Path
from unittest.mock import patch
import ai,server
from voice_text import build_instructions

class V41(unittest.TestCase):
    med=dict(name='paracetamol',strength='500 mg',dose='1 tablet',frequency='twice daily',timing='after meal',duration='3 day',instructions='Drink plenty of fluids and get proper rest.')
    def test_advice(self):
        for lang, phrase in [('mr-IN','विश्रांती'),('hi-IN','आराम')]:
            result=build_instructions([self.med],lang)
            self.assertIn(phrase,result);self.assertNotRegex(result,'[A-Za-z]')
    def test_corrupt_advice_blocked(self):
        with self.assertRaisesRegex(ValueError,'additional instructions'):
            build_instructions([dict(self.med,instructions='Take this fever tablet of the mill. Drink plenty of fluids and get proper rest.')],'mr-IN')
    def test_preapproval_gate(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(server,'DB',Path(tmp)/'demo.db'),patch.object(ai,'key',return_value=''):
            http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
            t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
            def req(med):
                data={'patientId':'p2','summary':{},'medications':[med],'reviewed':True}
                def post(path,payload):
                    r=urllib.request.Request(f'http://127.0.0.1:{http.server_port}/api/{path}',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
                    with urllib.request.urlopen(r) as f:return json.load(f)
                preview=post('voice-preview',{**data,'language':'mr-IN','demo':True})
                return post('approve',{**data,'voiceToken':preview['token'],'voiceLanguage':'mr-IN','voiceReviewed':True})
            try:
                with self.assertRaises(urllib.error.HTTPError) as e:req(dict(self.med,dose='1'))
                self.assertIn('quantity and unit',json.loads(e.exception.read())['error'])
                self.assertTrue(req(self.med)['approvedAt'])
            finally:http.shutdown();http.server_close();t.join()
