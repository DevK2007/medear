"""Medear synthetic-data prototype; standard library only."""
import json, os, re, sqlite3, uuid, secrets, hmac, base64
import delivery
import ai
import speakers
import voice_preview
from voice_text import build_instructions, regional_issues
from datetime import datetime, timezone
from contextlib import contextmanager
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
ROOT=Path(__file__).resolve().parent
DB=Path(os.environ.get('MEDEAR_DB',str(ROOT/'data'/'medear.db')))
PATIENTS=[dict(id='p1',name='Aarav Deshmukh',age=32,sex='Male',language='Hindi',phone='Demo only',abha='DEMO-001',allergies=['Penicillin'],conditions=[],history='Previous visit: headache, resolved.'),dict(id='p2',name='Sunita Patil',age=58,sex='Female',language='Marathi',phone='Demo only',abha='DEMO-002',allergies=[],conditions=['Hypertension'],history='Previous visit: routine blood pressure review.'),dict(id='p3',name='Rohan Shah',age=24,sex='Male',language='English',phone='Demo only',abha='DEMO-003',allergies=[],conditions=[],history='No recorded previous visit.')]
@contextmanager
def db():
    DB.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE IF NOT EXISTS patients (id TEXT PRIMARY KEY, body TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS visits (id TEXT PRIMARY KEY, patient TEXT, body TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS deliveries (visit TEXT PRIMARY KEY, body TEXT NOT NULL)')
    for p in PATIENTS: c.execute('INSERT OR IGNORE INTO patients VALUES (?,?)',(p['id'],json.dumps(p)))
    c.commit()
    try:
        with c: yield c
    finally: c.close()

def extract(text):
    clinical=[]; casual=[]; meds=[]; summary={k:'' for k in ['complaints','duration','history','examination','diagnosis','investigations','followup']}; flags=[]
    # Explicit speaker and field markers are required for doctor decisions.
    fields={'complaints':'complaints','duration':'duration','history':'history','exam':'examination','examination':'examination','diagnosis':'diagnosis','investigations':'investigations','followup':'followup','follow-up':'followup'}
    for line in text.splitlines():
        line=line.strip()
        if not line: continue
        if re.fullmatch(r'(?:patient:|doctor:)?\s*(?:hello|hi|good morning|namaste|नमस्ते|नमस्कार|how are you|traffic was heavy|nice weather)[.!?]*',line,re.I): casual.append(line); continue
        clinical.append(line)
        m=re.match(r'^(patient|doctor):\s*([\w-]+)\s*:\s*(.+)$',line,re.I)
        if m:
            role,key,value=m.groups(); key=key.lower(); role=role.lower()
            if key in fields and (role=='doctor' or key in ['complaints','duration','history']): summary[fields[key]]=value
            elif key=='rx' and role=='doctor':
                parts=[x.strip() for x in value.split('|')]
                if len(parts)==7 and all(parts): meds.append(dict(zip(['name','strength','dose','frequency','timing','duration','instructions'],parts)))
                else: flags.append('Incomplete explicit medication entry; manually verify.')
    if not summary['complaints']: flags.append('Complaints not explicitly structured; review transcript and enter manually.')
    if not summary['diagnosis']: flags.append('No explicitly labelled doctor diagnosis; leave blank or enter after review.')
    flags.append('Rule-based demo extraction only. Unstructured speech requires manual review.')
    return dict(summary=summary,medications=meds,clinical=clinical,casual=casual,flags=flags)

def validate(data,patient):
    flags=[]; seen=set()
    for m in data.get('medications',[]):
        if not all(str(m.get(k,'')).strip() for k in ['name','strength','dose','frequency','timing','duration']): flags.append('Incomplete medication row.')
        name=str(m.get('name','')).strip().casefold()
        if name in seen: flags.append('Duplicate medication name: '+name)
        seen.add(name)
        for allergy in patient.get('allergies',[]):
            if allergy.casefold() in name: flags.append('Possible exact-text allergy match: '+allergy)
    return flags

def load_patient(c,id):
    row=c.execute('SELECT body FROM patients WHERE id=?',(id,)).fetchone()
    return json.loads(row[0]) if row else None

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw): super().__init__(*a,directory=str(ROOT/'public'),**kw)
    def end_headers(self):
        self.send_header('Cache-Control','no-store')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        super().end_headers()
    def reply(self,obj,status=200):
        b=json.dumps(obj,ensure_ascii=False).encode(); self.send_response(status); self.send_header('Content-Type','application/json; charset=utf-8'); self.send_header('Content-Length',str(len(b))); self.end_headers(); self.wfile.write(b)
    def clinician_access(self):
        password=delivery.env('MEDEAR_OPERATOR_PASSWORD')
        if not password and not delivery.live(): return True
        expected='Basic '+base64.b64encode(('medear:'+password).encode()).decode()
        if password and hmac.compare_digest(self.headers.get('Authorization',''),expected):return True
        self.send_response(401);self.send_header('WWW-Authenticate','Basic realm="Medear demo operator"');self.send_header('Content-Length','0');self.end_headers();return False
    def do_GET(self):
        if self.path.split('?')[0] not in ('/patient.html','/patient.js','/style.css') and not self.clinician_access():return

        if self.path=='/api/config': return self.reply({'ai':bool(ai.key()),'version':'7.2'})
        if self.path=='/api/patients':
            with db() as c: return self.reply([json.loads(r[0]) for r in c.execute('SELECT body FROM patients')])
        if self.path.startswith('/api/visits/'):
            with db() as c:
                visits=[json.loads(r[0]) for r in c.execute('SELECT body FROM visits WHERE patient=? ORDER BY rowid DESC',(self.path.split('/')[-1],))]
                for v in visits: v.pop('portalToken',None)
                return self.reply(visits)
        return super().do_GET()
    def do_POST(self):
        if self.path not in ('/api/patient-view','/api/patient-audio','/api/patient-pdf') and not self.clinician_access():return
        # Refuse cross-origin browser writes. No CORS access is granted.
        origin=self.headers.get('Origin')
        if origin and origin not in ('http://'+self.headers.get('Host',''),'https://'+self.headers.get('Host','')):return self.reply({'error':'Cross-origin request blocked.'},403)
        try:
            length=int(self.headers.get('Content-Length','0'))
            if length>(18000000 if self.path=='/api/speakers' else 12000000): return self.reply({'error':'Request too large'},413)
            d=json.loads(self.rfile.read(length))
            if self.path in ('/api/patient-view','/api/patient-audio','/api/patient-pdf'):
                token=d.get('token','')
                if not isinstance(token,str) or not 40<=len(token)<=60: return self.reply({'error':'Invalid or revoked link.'},404)
                with db() as c:
                    visits=[json.loads(r[0]) for r in c.execute('SELECT body FROM visits')]
                visit=next((v for v in visits if hmac.compare_digest(v.get('portalToken',''),token)),None)
                if not delivery.valid_visit(visit): return self.reply({'error':'Invalid, expired or revoked link.'},404)
                preview=visit['voicePreview']
                if self.path=='/api/patient-view':
                    return self.reply({'text':preview['text'],'language':preview['language'],'audioAvailable':bool(ai.key()),'summary':{k:visit['summary'].get(k,'') for k in ('complaints','diagnosis','followup')},'visitDate':visit['approvedAt'],'expiresAt':delivery.expires(visit)})
                if self.path=='/api/patient-pdf':
                    with db() as c:p=load_patient(c,visit['patientId'])
                    try:return self.reply({'pdf':base64.b64encode(delivery.pdf(visit,p)).decode()})
                    except ValueError as e:return self.reply({'error':str(e)},400)
                    except Exception:return self.reply({'error':'PDF could not be generated.'},502)
                if not ai.key(): return self.reply({'error':'Audio service not configured; use an installed browser voice.'},400)
                try: return self.reply(ai.voice(preview['text'],preview['language']))
                except Exception: return self.reply({'error':'Audio service unavailable. Retry.'},502)
            if self.path in ('/api/delivery-status','/api/whatsapp-send','/api/prescription-pdf'):
                with db() as c:
                    row=c.execute('SELECT body FROM visits WHERE id=?',(d.get('id'),)).fetchone()
                    visit=json.loads(row[0]) if row else None
                    if not delivery.valid_visit(visit):return self.reply({'error':'An active approved prescription is required.'},403)
                    p=load_patient(c,visit['patientId'])
                    record=c.execute('SELECT body FROM deliveries WHERE visit=?',(visit['id'],)).fetchone()
                if self.path=='/api/prescription-pdf':
                    try:return self.reply({'pdf':base64.b64encode(delivery.pdf(visit,p)).decode()})
                    except ValueError as e:return self.reply({'error':str(e)},400)
                    except Exception:return self.reply({'error':'PDF could not be generated.'},502)
                if self.path=='/api/delivery-status':
                    return self.reply({'live':delivery.live(),'configured':delivery.configuration(),'record':json.loads(record[0]) if record else None})
                if d.get('consent') is not True or d.get('verified') is not True:return self.reply({'error':'Confirm consent and the recipient number before sending.'},400)
                if not delivery.live():return self.reply({'mode':'demo','status':'preview','parts':['voice','pdf','link'],'link':delivery.link(visit),'message':'Simulation only. No WhatsApp message was sent.'})
                if not delivery.configuration():return self.reply({'error':'Live WhatsApp configuration incomplete. See README.'},400)
                phone=delivery.normalize_phone(d.get('phone',''))
                if phone!=delivery.normalize_phone(delivery.env('WHATSAPP_TEST_RECIPIENT')):return self.reply({'error':'Only the configured test recipient is allowed in this prototype.'},400)
                if d.get('windowConfirmed') is not True:return self.reply({'error':'Confirm the recipient messaged the business within the last 24 hours.'},400)
                if not ai.key():return self.reply({'error':'Configure Sarvam to generate voice audio.'},400)
                with delivery.LOCK:
                    with db() as c:
                        row=c.execute('SELECT body FROM visits WHERE id=?',(visit['id'],)).fetchone()
                        if not row or not delivery.valid_visit(json.loads(row[0])):return self.reply({'error':'Approval revoked or expired.'},403)
                        if c.execute('SELECT 1 FROM deliveries WHERE visit=?',(visit['id'],)).fetchone():return self.reply({'error':'A live attempt already exists. Check its status; do not blindly resend.'},409)
                        state={'mode':'live','status':'preparing','parts':{},'recipientLast4':phone[-4:]}
                        c.execute('INSERT INTO deliveries VALUES (?,?)',(visit['id'],json.dumps(state)))
                    def save():
                        with db() as c:c.execute('UPDATE deliveries SET body=? WHERE visit=?',(json.dumps(state),visit['id']))
                    def progress(kind,message_id):
                        state['parts'][kind]={'status':'accepted','id':message_id};state['status']='sending';save()
                    try:
                        preview=visit['voicePreview'];wav=base64.b64decode(ai.voice(preview['text'],preview['language'])['audio'],validate=True)
                        delivery.send(visit,p,phone,wav,progress);state['status']='accepted';save()
                        return self.reply(state)
                    except Exception as e:
                        state['status']='failed_or_unknown';state['error']=str(e) if isinstance(e,(ValueError,RuntimeError)) else 'Delivery failed. Check provider status before retrying.';save()
                        return self.reply(state)
            if self.path=='/api/speakers':
                try:
                    if d.get('audio'):
                        if not ai.key(): return self.reply({'error':'Sarvam key required for acoustic separation.'},400)
                        try:
                            turns=speakers.diarize(d['audio'],d.get('language','unknown'))
                            method='acoustic'
                        except Exception:
                            if not d.get('text','').strip(): raise
                            turns=speakers.text_turns(str(d['text']));method='text-fallback'
                    else:
                        turns=speakers.text_turns(str(d.get('text','')));method='text'
                    if not d.get('demo'):
                        try: turns=speakers.suggest_roles(turns)
                        except Exception: method += '-manual' # preserve turns if role inference fails
                    return self.reply({'turns':turns,'method':method})
                except ValueError as e: return self.reply({'error':str(e)},400)
                except Exception as e: return self.reply({'error':'Speaker separation failed: '+type(e).__name__+'. Try text-only role review.'},502)
            if self.path=='/api/extract':
                try: turns=speakers.validated_turns(d)
                except ValueError as e: return self.reply({'error':str(e)},400)
                try:
                    if not ai.key() or d.get('demo'):
                        result=extract('\n'.join(t['role']+': '+t['text'] for t in turns if t['role']!='Unknown'));result['speakerTurns']=turns
                        return self.reply(result)
                    return self.reply(speakers.extract_reviewed(turns))
                except ai.ChatResponseError as e: return self.reply({'error':str(e)},502)
                except Exception as e: return self.reply({'error':'Clinical extraction failed: '+type(e).__name__},502)
            if self.path in ('/api/voice-preview','/api/voice-revise'):
                with db() as c: p=load_patient(c,d.get('patientId'))
                if not p: return self.reply({'error':'Unknown patient'},400)
                try:
                    summary=voice_preview.clean_summary(d.get('summary',{})); followup=summary['followup']
                    if self.path=='/api/voice-revise':
                        return self.reply(voice_preview.revise(d.get('token'),p['id'],d.get('medications'),d.get('language'),followup,summary,d.get('text')))
                    return self.reply(voice_preview.prepare(p['id'],d.get('medications'),d.get('language'),followup,bool(ai.key()) and not d.get('demo'),summary))
                except ValueError as e: return self.reply({'error':str(e)},400)
                except Exception: return self.reply({'error':'Voice preview service unavailable. Retry or use a supported demo template.'},502)
            if self.path=='/api/voice-check':
                meds=d.get('medications',[])
                if not isinstance(meds,list) or len(meds)>100 or any(not isinstance(m,dict) for m in meds): return self.reply({'error':'Invalid medication rows'},400)
                keys=['name','strength','dose','frequency','timing','duration','instructions']
                meds=[{k:str(m.get(k,'')) for k in keys} for m in meds]
                return self.reply({'issues':regional_issues(meds,d.get('language','mr-IN'))})
            if self.path in ['/api/transcribe','/api/voice','/api/instructions']:
                if self.path not in ['/api/instructions'] and not ai.key(): return self.reply({'error':'Sarvam key not configured'},400)
                try:
                    if self.path=='/api/transcribe': return self.reply(ai.transcribe(d))
                    with db() as c:
                        row=c.execute('SELECT body FROM visits WHERE id=?',(d.get('id'),)).fetchone()
                    if not row: return self.reply({'error':'Approval required'},403)
                    visit=json.loads(row[0]); lang=d.get('language','en-IN')
                    try:
                        if visit.get('voicePreview'):
                            if visit['voicePreview']['language']!=lang: raise ValueError('Change voice language in Review and reapprove the new explanation.')
                            text=visit['voicePreview']['text']
                        else: raise ValueError('This older visit has no verified voice explanation. Re-review in V6.')
                    except ValueError as e:
                        return self.reply({'error':str(e)},400)
                    if self.path=='/api/instructions': return self.reply({'text':text})
                    return self.reply(ai.voice(text,lang))
                except ai.ChatResponseError as e:
                    return self.reply({'error':str(e)},502)
                except Exception as e:
                    status=getattr(e,'status_code',None)
                    return self.reply({'error':'Sarvam request failed: '+type(e).__name__+(f' HTTP {status}' if isinstance(status,int) else '')},502)
            if self.path=='/api/revoke':
                with delivery.LOCK,db() as c:
                    c.execute('DELETE FROM visits WHERE id=?',(d.get('id'),))
                return self.reply({'ok':True})
            with db() as c:
                if self.path=='/api/patients':
                    if not str(d.get('name','')).strip(): return self.reply({'error':'Name required'},400)
                    try:
                        raw=str(d.get('phone','')).strip()
                        d['phone']='+'+delivery.normalize_phone(raw) if raw else ''
                    except ValueError as e: return self.reply({'error':str(e)},400)
                    d['id']=uuid.uuid4().hex; d['abha']='DEMO-'+d['id'][:6]; c.execute('INSERT INTO patients VALUES (?,?)',(d['id'],json.dumps(d))); return self.reply(d)
                if self.path=='/api/approve':
                    d.pop('voicePreview',None)
                    p=load_patient(c,d.get('patientId'))
                    if not p: return self.reply({'error':'Unknown patient'},400)
                    flags=validate(d,p)
                    if flags: return self.reply({'error':'; '.join(flags)},400)
                    if not d.get('reviewed'): return self.reply({'error':'Explicit review required'},400)
                    d['summary']=voice_preview.clean_summary(d.get('summary',{}))
                    if d.get('voiceReviewed') is not True: return self.reply({'error':'Verify the generated patient explanation before approval.'},400)
                    try: d['voicePreview']=voice_preview.verify(d.get('voiceToken'),p['id'],d.get('medications',[]),d.get('voiceLanguage'),d['summary']['followup'],d['summary'])
                    except ValueError as e: return self.reply({'error':str(e)},400)
                    d['portalToken']=secrets.token_urlsafe(32)
                    clinic=d.get('clinic',{})
                    d['clinic']={k:str(clinic.get(k,''))[:120] for k in ('clinic','doctor','specialty','registration','address','preset')} if isinstance(clinic,dict) else {}
                    d.pop('voiceToken',None)
                    for m in d.get('medications',[]):
                        if not str(m.get('instructions','')).strip(): m['instructions']='No additional instructions'
                    d['id']=uuid.uuid4().hex; d['approvedAt']=datetime.now(timezone.utc).isoformat(); c.execute('INSERT INTO visits VALUES (?,?,?)',(d['id'],p['id'],json.dumps(d,ensure_ascii=False))); return self.reply(d)
            return self.reply({'error':'Not found'},404)
        except (ValueError,TypeError,KeyError,AttributeError) as e: return self.reply({'error':'Invalid request'},400)

if __name__=='__main__':
    with db(): pass
    port=int(os.environ.get('PORT','3000')); print(f'Medear running at http://localhost:{port}',flush=True); ThreadingHTTPServer((os.environ.get('MEDEAR_BIND','127.0.0.1'),port),Handler).serve_forever()
