import unittest, tempfile, threading, json, urllib.request, urllib.error
from pathlib import Path
from unittest.mock import patch
import ai, server, voice_preview

MED=dict(name='Paracetamol',strength='500 mg',dose='1 tablet',frequency='twice daily',timing='after meals',duration='3 days',instructions='')
class V6(unittest.TestCase):
    def test_full_summary_prompt(self):
        summary={'complaints':'Fever','diagnosis':'Suspected viral infection','followup':'Review if worse'}
        with patch.object(ai,'chat',return_value={'text':'ताप आहे. निदान अद्याप निश्चित नाही.'}) as chat:
            voice_preview.generate([MED],'mr-IN',use_ai=True,summary=summary)
            self.assertEqual(chat.call_args.args[1]['clinical_summary']['diagnosis'],summary['diagnosis'])
            self.assertIn('retaining uncertainty',chat.call_args.args[0])
    def test_keyless_full_visit(self):
        text,_=voice_preview.generate([MED],'mr-IN',summary={'complaints':'Fever','diagnosis':'Not established; further evaluation required','followup':'Review after clinical assessment'})
        self.assertIn('ताप',text);self.assertIn('नेमका आजार काय आहे, हे अजून ठरलेलं नाही',text);self.assertIn('पॅरासिटामॉल',text);self.assertIn('पुन्हा डॉक्टरांना भेटा',text);self.assertNotRegex(text,'[A-Za-z]')
    def test_no_medication_visit(self):
        text,_=voice_preview.generate([],'en-IN',summary={'complaints':'Fever','diagnosis':'Not established'})
        self.assertIn('Fever',text);self.assertNotIn('Take',text)
    def test_keyless_unknown_summary_blocked(self):
        with self.assertRaises(ValueError):voice_preview.generate([MED],'mr-IN',summary={'diagnosis':'Unknown unsupported phrase'})
    def test_summary_bound_to_token(self):
        summary={'complaints':'Fever','diagnosis':'Not established'}
        v=voice_preview.prepare('p1',[MED],'en-IN','',False,summary)
        with self.assertRaises(ValueError):voice_preview.verify(v['token'],'p1',[MED],'en-IN','',{'complaints':'Fever','diagnosis':'Changed'})
    def test_http_portal_and_revised_audio(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(server,'DB',Path(tmp)/'test.db'),patch.object(ai,'key',return_value='test'):
            http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
            def req(path,d):
                r=urllib.request.Request(f'http://127.0.0.1:{http.server_port}/api/{path}',data=json.dumps(d).encode(),headers={'Content-Type':'application/json'})
                with urllib.request.urlopen(r) as f:return json.load(f)
            try:
                base={'patientId':'p2','summary':{'complaints':'Fever'},'medications':[MED],'language':'mr-IN','demo':True}
                v=req('voice-preview',base)
                edited=v['text']+'\nतुमच्या डॉक्टरांना विचारा.'
                v=req('voice-revise',{**base,'token':v['token'],'text':edited})
                d={**base,'voiceLanguage':'mr-IN','voiceToken':v['token'],'voiceReviewed':True,'reviewed':True}
                with self.assertRaises(urllib.error.HTTPError):req('approve',{**d,'summary':{'complaints':'Changed'}})
                with self.assertRaises(urllib.error.HTTPError):req('approve',{**d,'voiceReviewed':False})
                visit=req('approve',d);token=visit['portalToken']
                self.assertEqual(req('patient-view',{'token':token})['text'],edited)
                with patch.object(ai,'voice',return_value={'audio':'mock'}) as voice:
                    self.assertEqual(req('patient-audio',{'token':token})['audio'],'mock');voice.assert_called_once_with(edited,'mr-IN')
                req('revoke',{'id':visit['id']})
                with self.assertRaises(urllib.error.HTTPError):req('patient-view',{'token':token})
                with self.assertRaises(urllib.error.HTTPError):req('patient-audio',{'token':token})
            finally:http.shutdown();http.server_close();t.join()
