import unittest,tempfile,threading,json,urllib.request,urllib.error,base64
from pathlib import Path
from unittest.mock import patch,MagicMock
import ai,server,voice_preview,speakers

class V5(unittest.TestCase):
    med=dict(name='Paracetamol',strength='500 mg',dose='1 tablet',frequency='twice daily',timing='after meals',duration='3 days',instructions='')
    def test_auto_language(self):
        client=MagicMock();client.speech_to_text.transcribe.return_value.transcript='नमस्कार';client.speech_to_text.transcribe.return_value.language_code='mr-IN'
        with patch.object(ai,'client',return_value=client):
            r=ai.transcribe({'audio':base64.b64encode(b'test').decode()})
        self.assertEqual(r['language'],'mr-IN');self.assertEqual(client.speech_to_text.transcribe.call_args.kwargs['language_code'],'unknown')
    def test_bare_dose_rejected_before_ai(self):
        with patch.object(ai,'chat') as chat:
            with self.assertRaisesRegex(ValueError,'quantity and unit'):voice_preview.generate([dict(self.med,dose='1')],'mr-IN',use_ai=True)
            chat.assert_not_called()
    def test_ai_localization_draft(self):
        with patch.object(ai,'chat',return_value={'text':'पॅरासिटामॉल ५०० मिलिग्रॅम. एक गोळी.'}):
            text,method=voice_preview.generate([self.med],'mr-IN',use_ai=True)
            self.assertIn('requires human verification',method);self.assertNotRegex(text,'[A-Za-z]')
        with patch.object(ai,'chat',return_value={'text':'एक tablet'}):
            with self.assertRaisesRegex(ValueError,'not fully localized'):voice_preview.generate([self.med],'mr-IN',use_ai=True)
    def test_snapshot_binding(self):
        r=voice_preview.prepare('p1',[self.med],'mr-IN','',False)
        self.assertEqual(voice_preview.verify(r['token'],'p1',[self.med],'mr-IN','')['text'],r['text'])
        for patient,med,lang,followup in [('p2',self.med,'mr-IN',''),('p1',dict(self.med,dose='2 tablets'),'mr-IN',''),('p1',self.med,'hi-IN',''),('p1',self.med,'mr-IN','changed')]:
            with self.assertRaises(ValueError):voice_preview.verify(r['token'],patient,[med],lang,followup)
    def test_voice_http_gate_and_audio_fallback(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(server,'DB',Path(tmp)/'test.db'),patch.object(ai,'key',return_value='test-only'),patch.object(speakers,'diarize',side_effect=RuntimeError),patch.object(speakers,'suggest_roles',side_effect=lambda x:x):
            http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
            def req(path,d):
                r=urllib.request.Request(f'http://127.0.0.1:{http.server_port}/api/{path}',data=json.dumps(d).encode(),headers={'Content-Type':'application/json'})
                with urllib.request.urlopen(r) as f:return json.load(f)
            try:
                self.assertEqual(req('speakers',{'audio':'fake','text':'Patient: Fever','language':'unknown'})['method'],'text-fallback')
                d={'patientId':'p2','summary':{},'medications':[self.med],'reviewed':True}
                with self.assertRaises(urllib.error.HTTPError):req('approve',d)
                v=req('voice-preview',{'patientId':'p2','medications':[self.med],'language':'mr-IN','demo':True})
                d.update(voiceReviewed=True,voiceToken=v['token'],voiceLanguage='mr-IN')
                approved=req('approve',d);self.assertEqual(req('instructions',{'id':approved['id'],'language':'mr-IN'})['text'],v['text'])
                with self.assertRaises(urllib.error.HTTPError):req('instructions',{'id':approved['id'],'language':'hi-IN'})
                with patch.object(ai,'voice',return_value={'audio':'mock'}) as voice:
                    self.assertEqual(req('voice',{'id':approved['id'],'language':'mr-IN'})['audio'],'mock');voice.assert_called_once_with(v['text'],'mr-IN')
                req('revoke',{'id':approved['id']})
                with self.assertRaises(urllib.error.HTTPError):req('instructions',{'id':approved['id'],'language':'mr-IN'})
            finally:http.shutdown();http.server_close();t.join()
