import unittest, json, tempfile, threading, urllib.request, urllib.error
from pathlib import Path
from unittest.mock import patch
import ai, speakers, server

def response(**kwargs):
    return dict(summary={},clinical=[],casual=[],flags=[],medications=[],**kwargs)
class V4(unittest.TestCase):
    def test_manual_labels_preserved(self):
        t=speakers.text_turns('Doctor: Hello\nPatient: मला ताप आहे.\nWho said this?')
        self.assertEqual([x['role'] for x in t],['Doctor','Patient','Unknown'])
    def test_diarized_timestamp_order(self):
        t=speakers.parse_diarization({'diarized_transcript':{'entries':[{'transcript':'मला ताप आहे','speaker_id':'1','start_time_seconds':3,'end_time_seconds':4},{'transcript':'काय झाले?','speaker_id':'0','start_time_seconds':0,'end_time_seconds':2}]}})
        self.assertEqual([x['speaker'] for x in t],['0','1'])
        self.assertEqual([x['role'] for x in t],['Unknown','Unknown'])
    def test_role_mapping_no_assumption(self):
        t=speakers.text_turns('मला ताप आहे. काय झाले?')
        with patch.object(ai,'key',return_value='test'),patch.object(ai,'chat',return_value={'roles':[{'id':0,'role':'Patient'},{'id':1,'role':'Doctor'}]}):
            self.assertEqual([x['role'] for x in speakers.suggest_roles(t)],['Patient','Doctor'])
    def test_conflicting_voice_cluster_unknown(self):
        t=[{'role':'Unknown','speaker':'1','text':'Hello'},{'role':'Unknown','speaker':'1','text':'Hi'}]
        with patch.object(ai,'key',return_value='test'),patch.object(ai,'chat',return_value={'roles':[{'id':0,'role':'Doctor'},{'id':1,'role':'Patient'}]}):
            self.assertEqual([x['role'] for x in speakers.suggest_roles(t)],['Unknown','Unknown'])
    def test_confirmation_required(self):
        with self.assertRaises(ValueError):speakers.validated_turns({'turns':[{'role':'Doctor','text':'test'}]})
    def test_patient_or_unknown_cannot_create_doctor_order(self):
        t=[{'id':0,'role':'Patient','text':'I took paracetamol yesterday.'},{'id':1,'role':'Unknown','text':'Take a tablet.'},{'id':2,'role':'Doctor','text':'How do you feel?'}]
        r=dict(summary={'diagnosis':'Fabricated'},clinical=[],casual=[],flags=[],medications=[{'name':'Paracetamol','source_id':0,'evidence':t[0]['text']},{'name':'Unknown','source_id':1,'evidence':t[1]['text']}],doctor_evidence={'diagnosis':{'source_id':0,'evidence':t[0]['text']}})
        with patch.object(ai,'chat',return_value=r) as call:
            out=speakers.extract_reviewed(t);self.assertFalse(out['medications']);self.assertEqual(out['summary']['diagnosis'],'');self.assertNotIn(t[1],call.call_args.args[1]['turns'])
    def test_exact_doctor_source(self):
        t=[{'id':0,'role':'Doctor','text':'Demo order A'}]
        r=dict(summary={},clinical=[],casual=[],flags=[],medications=[{'name':'A','source_id':0,'evidence':'Demo order A'},{'name':'B','source_id':0,'evidence':'invented'}])
        with patch.object(ai,'chat',return_value=r):self.assertEqual([m['name'] for m in speakers.extract_reviewed(t)['medications']],['A'])
    def test_unknown_only_no_api_call(self):
        with patch.object(ai,'chat') as call:
            out=speakers.extract_reviewed([{'id':0,'role':'Unknown','text':'test'}]);call.assert_not_called();self.assertFalse(out['medications'])
    def test_role_json_validation(self):
        raw={'choices':[{'message':{'content':'{"roles": []}'}}]}
        self.assertEqual(ai.parse_chat_response(raw,'roles'),{'roles':[]})
        with self.assertRaises(ai.ChatResponseError):ai.parse_chat_response(raw)
    def test_batch_sdk_contract_mock(self):
        import io, wave, base64
        from unittest.mock import MagicMock
        b=io.BytesIO()
        with wave.open(b,'wb') as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(16000);f.writeframes(b'\x00\x00'*1600)
        client=MagicMock();job=client.speech_to_text_job.create_job.return_value
        def download(output_dir):
            Path(output_dir,'0.json').write_text(json.dumps({'diarized_transcript':{'entries':[{'transcript':'Test','speaker_id':'1','start_time_seconds':0,'end_time_seconds':0.1}]}}))
        job.download_outputs.side_effect=download
        with patch.object(ai,'client',return_value=client):
            self.assertEqual(speakers.diarize(base64.b64encode(b.getvalue()).decode(),'mr-IN')[0]['speaker'],'1')
        self.assertTrue(client.speech_to_text_job.create_job.call_args.kwargs['with_diarization'])
    def test_v4_keyless_http_flow(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(server,'DB',Path(tmp)/'demo.db'),patch.object(ai,'key',return_value=''):
            http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
            thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
            base=f'http://127.0.0.1:{http.server_port}/api/'
            def req(path,data=None):
                r=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
                with urllib.request.urlopen(r) as f:return json.load(f)
            try:
                t=req('speakers',{'text':'Patient: complaints: Fever\nDoctor: rx: Paracetamol | 500 mg | 1 tablet | twice daily | after meals | 3 days | Take 1 tablet after meals.','demo':True})['turns']
                with self.assertRaises(urllib.error.HTTPError):req('extract',{'turns':t,'demo':True})
                d=req('extract',{'turns':t,'speakersReviewed':True,'demo':True})
                self.assertEqual(d['summary']['complaints'],'Fever');self.assertEqual(len(d['medications']),1)
                payload={'patientId':'p2','summary':d['summary'],'medications':d['medications'],'reviewed':True}
                preview=req('voice-preview',{**payload,'language':'mr-IN','demo':True})
                v=req('approve',{**payload,'voiceToken':preview['token'],'voiceLanguage':'mr-IN','voiceReviewed':True})
                self.assertNotRegex(req('instructions',{'id':v['id'],'language':'mr-IN'})['text'],'[A-Za-z]')
                req('revoke',{'id':v['id']})
                with self.assertRaises(urllib.error.HTTPError):req('instructions',{'id':v['id'],'language':'mr-IN'})
            finally:http.shutdown();http.server_close();thread.join()
