import unittest,re,json,tempfile,threading,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
import server,ai
from voice_text import build_instructions
class V3(unittest.TestCase):
    med=dict(name='Paracetamol',strength='500 mg',dose='1 tablet',frequency='twice daily',timing='after meals',duration='3 days',instructions='Take 1 tablet after meals.')
    def test_no_latin(self):
        for lang in ['mr-IN','hi-IN']:
            self.assertIsNone(re.search('[A-Za-z]',build_instructions([self.med],lang)))
    def test_unknown_name_blocked(self):
        with self.assertRaises(ValueError):build_instructions([dict(self.med,name='Unverified brand')],'mr-IN')
    def test_casual_filter(self):
        text='नमस्कार. मला ताप आहे.'
        result=dict(summary={},medications=[],clinical=['मला ताप आहे.'],casual=['नमस्कार.','मला ताप आहे.'],flags=[])
        with patch.object(ai,'chat',return_value=result):
            self.assertEqual(ai.extract_ai(text)['casual'],['नमस्कार.'])
    def test_http_keyless_approval(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(server,'DB',Path(tmp)/'demo.db'),patch.object(ai,'key',return_value=''):
            http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
            t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
            base=f'http://127.0.0.1:{http.server_port}/api/'
            def request(path,data=None):
                req=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
                with urllib.request.urlopen(req) as r:return json.load(r)
            try:
                self.assertEqual(request('config'),{'ai':False,'version':'7.0'})
                self.assertEqual(len(request('patients')),3)
                with self.assertRaises(urllib.error.HTTPError):request('instructions',{'id':'fake','language':'mr-IN'})
                d={'patientId':'p1','summary':{},'medications':[self.med],'reviewed':True}
                preview=request('voice-preview',{**d,'language':'mr-IN','demo':True})
                v=request('approve',{**d,'voiceToken':preview['token'],'voiceLanguage':'mr-IN','voiceReviewed':True})
                self.assertNotRegex(request('instructions',{'id':v['id'],'language':'mr-IN'})['text'],'[A-Za-z]')
                request('revoke',{'id':v['id']})
                with self.assertRaises(urllib.error.HTTPError):request('instructions',{'id':v['id'],'language':'mr-IN'})
            finally:http.shutdown();http.server_close();t.join()
