"""Synthetic-only WhatsApp delivery adapter and PDF rendering."""
import os, re, io, base64, subprocess, shutil, uuid
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlsplit
from xml.sax.saxutils import escape
from threading import Lock

LOCK=Lock()

def env(name,default=''):
    if name in os.environ: return os.environ[name]
    path=Path(__file__).with_name('.env')
    if path.exists():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            k,sep,v=line.partition('=')
            if sep and k.strip()==name:return v.strip().strip('"').strip("'")
    return default

def live(): return env('WHATSAPP_LIVE')=='1'
def configuration():
    base=env('MEDEAR_PUBLIC_URL').rstrip('/')
    p=urlsplit(base)
    valid=bool(p.scheme=='https' and p.hostname and p.hostname not in ('localhost','127.0.0.1') and not p.username and not p.password and not p.query and not p.fragment and not p.path)
    return bool(env('WHATSAPP_TOKEN') and re.fullmatch(r'\d+',env('WHATSAPP_PHONE_NUMBER_ID')) and re.fullmatch(r'v\d+\.\d+',env('WHATSAPP_GRAPH_VERSION')) and valid and env('WHATSAPP_TEST_RECIPIENT') and env('MEDEAR_OPERATOR_PASSWORD'))
def normalize_phone(value):
    value=re.sub(r'[\s()+-]','',str(value))
    if not re.fullmatch(r'[1-9][0-9]{7,14}',value): raise ValueError('Enter a WhatsApp number with country code, e.g. +91 followed by the 10-digit number.')
    return value

def link(visit, external=False):
    path='/patient.html#'+visit['portalToken']
    return env('MEDEAR_PUBLIC_URL').rstrip('/')+path if external else path

def expires(visit):
    from datetime import timedelta
    return (datetime.fromisoformat(visit['approvedAt'])+timedelta(days=7)).isoformat()
def valid_visit(visit):
    try:return bool(visit and visit.get('voicePreview') and datetime.fromisoformat(expires(visit))>datetime.now(timezone.utc))
    except (ValueError,TypeError,KeyError):return False

def pdf(visit,patient):
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,KeepTogether
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.colors import HexColor
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.pagesizes import A4
    labels={'complaints':'Symptoms','duration':'Duration','history':'Relevant history','examination':'Examination & vitals','diagnosis':'Doctor assessment','investigations':'Tests','followup':'Follow-up'}
    vals=[str(patient.get(k,'')) for k in ('name','age','sex')]+[str(v) for v in visit['summary'].values()]+[str(v) for m in visit['medications'] for v in m.values()]
    clinic=visit.get('clinic',{}); vals+=list(clinic.values()); text=' '.join(vals)
    font='Helvetica'; shaping=0
    # Do not silently omit or corrupt non-Latin characters.
    if any(ord(c)>255 for c in text):
        candidates=[env('MEDEAR_PDF_FONT'),r'C:\Windows\Fonts\Nirmala.ttf','/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf']
        for path in candidates:
            if path and Path(path).is_file():
                f=TTFont('MedearUnicode'+str(abs(hash(path))),path,shapable=True)
                if all(ord(c) in f.face.charToGlyph for c in text if not c.isspace()):
                    pdfmetrics.registerFont(f);font=f.fontName;break
        if font=='Helvetica':raise ValueError('PDF font does not cover the approved prescription. Configure MEDEAR_PDF_FONT or use browser Print / Save PDF.')
        if any('\u0900'<=c<='\u097f' for c in text):
            try:import uharfbuzz
            except ImportError:raise ValueError('Install reportlab[shaping] for Hindi/Marathi PDF text, or use browser Print / Save PDF.')
            shaping=1
    def style(name,size,leading,color):return ParagraphStyle(name,fontName=font,fontSize=size,leading=leading,textColor=HexColor(color),spaceAfter=6,shaping=shaping)
    normal=style('body',10,15,'#25384E'); heading=style('heading',13,19,'#2459D9'); title=style('title',25,32,'#172B43'); tiny=style('tiny',9,13,'#596C82')
    def p(s,st=normal):return Paragraph(escape(str(s)).replace('\n','<br/>'),st)
    stream=io.BytesIO(); story=[p('Medear / '+(clinic.get('clinic') or 'Demo clinic'),heading),p('Outpatient prescription',title),p('Synthetic demonstration only. Not for clinical use.',tiny)]
    doctor=' | '.join(clinic.get(k,'') for k in ('doctor','specialty','registration','address') if clinic.get(k));
    if doctor:story.append(p(doctor))
    story.extend([p(f"Patient: {patient.get('name','')}  |  Age: {patient.get('age','')}  |  Sex: {patient.get('sex','')}"),p('Visit: '+datetime.fromisoformat(visit['approvedAt']).strftime('%d %b %Y')),Spacer(1,8),p('Clinical summary',heading)])
    for k,l in labels.items():
        if visit['summary'].get(k):story.append(p(l+': '+visit['summary'][k]))
    story.extend([Spacer(1,10),p('Medication instructions',heading)])
    for i,m in enumerate(visit['medications'],1):
        story.extend([p(f"{i}. {m.get('name','')} | {m.get('strength','')}",heading),p('Dose: '+m.get('dose','')+' | Frequency: '+m.get('frequency','')+' | Timing: '+m.get('timing','')+' | Duration: '+m.get('duration','')),p('Instructions: '+m.get('instructions','')),Spacer(1,5)])
    if not visit['medications']:story.append(p('No medication recorded.'))
    def footer(c,d):
        c.setFont('Helvetica',8);c.setFillColor(HexColor('#596C82'));c.drawString(42,25,'Demo only | Reviewed, not a signed clinical prescription');c.drawRightString(A4[0]-42,25,str(d.page))
    SimpleDocTemplate(stream,pagesize=A4,leftMargin=42,rightMargin=42,topMargin=40,bottomMargin=42).build(story,onFirstPage=footer,onLaterPages=footer)
    return stream.getvalue()

def opus(wav):
    ffmpeg=shutil.which('ffmpeg')
    if not ffmpeg:raise ValueError('FFmpeg is needed for native WhatsApp voice messages. Install it and restart Medear.')
    r=subprocess.run([ffmpeg,'-nostdin','-hide_banner','-loglevel','error','-i','pipe:0','-vn','-ac','1','-c:a','libopus','-b:a','32k','-f','ogg','pipe:1'],input=wav,capture_output=True,timeout=60)
    if r.returncode or not r.stdout.startswith(b'OggS') or len(r.stdout)>16_000_000:raise ValueError('Could not encode WhatsApp voice note.')
    return r.stdout

def graph(path,**kwargs):
    import requests
    url='https://graph.facebook.com/'+env('WHATSAPP_GRAPH_VERSION')+'/'+env('WHATSAPP_PHONE_NUMBER_ID')+'/'+path
    try:
        r=requests.post(url,headers={'Authorization':'Bearer '+env('WHATSAPP_TOKEN')},timeout=45,**kwargs)
        d=r.json()
    except Exception:raise RuntimeError('Meta connection failed; message status may be unknown.') from None
    if not r.ok:raise RuntimeError('Meta rejected the request (HTTP '+str(r.status_code)+', code '+str(d.get('error',{}).get('code','unknown'))+'). Check the messaging window and configuration.')
    return d

def upload(content,mime,filename):
    return graph('media',data={'messaging_product':'whatsapp'},files={'file':(filename,content,mime)})['id']
def message(phone,kind,payload):
    d=graph('messages',json={'messaging_product':'whatsapp','recipient_type':'individual','to':phone,'type':kind,kind:payload})
    return d['messages'][0]['id']

def send(visit,patient,phone,wav,progress):
    # All assets prepared before first message. No automatic retries of sends.
    audio=opus(wav); doc=pdf(visit,patient)
    aid=upload(audio,'audio/ogg','medear-voice.ogg'); did=upload(doc,'application/pdf','medear-prescription.pdf')
    progress('voice',message(phone,'audio',{'id':aid,'voice':True}))
    progress('pdf',message(phone,'document',{'id':did,'filename':'Medear-prescription.pdf'}))
    texts={'mr-IN':'तुमच्या डॉक्टरांच्या सूचना पुन्हा ऐकण्यासाठी आणि प्रिस्क्रिप्शन पाहण्यासाठी: ','hi-IN':'डॉक्टर की बताई बातें फिर से सुनने और प्रिस्क्रिप्शन देखने के लिए: ','en-IN':'Listen again and view your prescription: '}
    progress('link',message(phone,'text',{'body':texts.get(visit['voicePreview']['language'],texts['en-IN'])+link(visit,True),'preview_url':False}))
