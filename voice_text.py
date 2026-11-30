"""Deterministic, conservative localization for synthetic demo prescriptions."""
import re

LANGS = ('en-IN', 'hi-IN', 'mr-IN')
NUM = r'([0-9]+(?:\.[0-9]+)?)'

def norm(s):
    return ' '.join(str(s).strip().lower().split()).rstrip('.')

def digits(s):
    return str(s).translate(str.maketrans('0123456789','०१२३४५६७८९'))

def localized(m, lang, row):
    mr = lang == 'mr-IN'
    def fail(field):
        raise ValueError(f'Medicine {row}: {field} is not supported or is ambiguous in the regional voice template. Edit again and verify the exact instructions before approval. English preview remains available.')
    name = str(m['name']).strip()
    # Known spelling only, never substitute one medicine for another.
    names = {'paracetamol':('पॅरासिटामॉल','पैरासिटामोल'), 'cetirizine':('सेटिरिझिन','सेटिरिज़िन'), 'ibuprofen':('आयबुप्रोफेन','आइबुप्रोफेन'), 'metformin':('मेटफॉर्मिन','मेटफॉर्मिन'), 'amoxicillin':('अमॉक्सिसिलिन','अमॉक्सिसिलिन'), 'ors':('ओआरएस','ओआरएस')}
    if norm(name) in names:
        name = names[norm(name)][0 if mr else 1]
    elif not re.fullmatch(r'[\u0900-\u097f0-9 .()+/-]+', name) or not re.search(r'[\u0904-\u0939]',name):
        fail('medicine name (doctor must verify and enter its exact regional-script spelling, or use English)')
    strength = re.fullmatch(NUM+r'\s*(mg|mcg|g|ml)', norm(m['strength']))
    if not strength: fail('strength (enter the exact strength or concentration; do not use vague values such as normal)')
    units={'mg':'मिलिग्रॅम' if mr else 'मिलीग्राम','mcg':'मायक्रोग्रॅम' if mr else 'माइक्रोग्राम','g':'ग्रॅम' if mr else 'ग्राम','ml':'मिलिलिटर' if mr else 'मिलीलीटर'}
    strength_text=digits(strength[1])+' '+units[strength[2]]
    dose_value=re.sub(r'^one\s+', '1 ',norm(m['dose']))
    dose=re.fullmatch(NUM+r'\s*(tablet|tablets|capsule|capsules|ml)',dose_value)
    if not dose: fail('dose (specify quantity AND unit per administration, e.g. tablet, capsule or ml; a bare number or per-day total is not enough)')
    n=digits(dose[1]); unit=dose[2]
    if unit.startswith('tablet'): dose_text=('एक' if dose[1]=='1' else n)+' '+(('गोळी' if dose[1]=='1' else 'गोळ्या') if mr else ('गोली' if dose[1]=='1' else 'गोलियाँ'))
    elif unit.startswith('capsule'): dose_text=('एक' if dose[1]=='1' else n)+' '+('कॅप्सूल' if mr else 'कैप्सूल')
    else: dose_text=n+' '+units['ml']
    freq=norm(m['frequency'])
    aliases={'once daily':'1','once a day':'1','daily':'1','once per day':'1','one time per day':'1','twice daily':'2','twice a day':'2','twice per day':'2','three times daily':'3','three times a day':'3','four times daily':'4','four times a day':'4'}
    count=aliases.get(freq)
    if count is None:
        mat=re.fullmatch(r'([1-9][0-9]*)\s+times?\s+(?:daily|a day|per day)',freq)
        if mat: count=mat[1]
    if count is None: fail('frequency (specify whether per day, if that was the doctor’s instruction)')
    number={'1':'एक','2':'दोन' if mr else 'दो','3':'तीन','4':'चार'}.get(count,digits(count))
    freq_text=('दिवसातून '+number+' वेळा') if mr else ('दिन में '+number+' बार')
    timing=norm(m['timing'])
    timing={'after having food':'after food','after meal':'after meals','after eating':'after food','before meal':'before meals','before having food':'before food','before eating':'before food'}.get(timing,timing)
    timings={'after meals':('जेवणानंतर','खाने के बाद'),'after food':('जेवणानंतर','खाने के बाद'),'before meals':('जेवणापूर्वी','खाने से पहले'),'before food':('जेवणापूर्वी','खाने से पहले'),'with food':('जेवणासोबत','खाने के साथ'),'with meals':('जेवणासोबत','खाने के साथ'),'at bedtime':('झोपण्यापूर्वी','सोने से पहले'),'empty stomach':('रिकाम्या पोटी','खाली पेट')}
    if timing not in timings: fail('timing')
    timing_text=timings[timing][0 if mr else 1]
    dur=re.fullmatch(r'([0-9]+)\s*(day|days|week|weeks)',norm(m['duration']))
    if not dur: fail('duration')
    d={'1':'एक','2':'दोन' if mr else 'दो','3':'तीन','4':'चार','5':'पाच' if mr else 'पाँच','6':'सहा' if mr else 'छह','7':'सात'}.get(dur[1],digits(dur[1])); week=dur[2].startswith('week')
    dur_text=d+' '+(('आठवडा' if dur[1]=='1' else 'आठवडे') if week and mr else ('सप्ताह' if week else ('दिवस' if mr else 'दिन')))
    # Translate only exact supported phrases. Never drop an unknown instruction.
    instruction=norm(m['instructions'])
    redundant={'','none','no additional instructions','no additional instruction','n/a','not applicable',f'take {norm(m["dose"])} {timing}',f'take {norm(m["dose"])} {freq} {timing}',f'take {norm(m["dose"])} {timing} for {norm(m["duration"])}',f'take {norm(m["dose"])} {norm(m["timing"])}',f'take {norm(m["name"])} for {norm(m["duration"])} {freq} {norm(m["timing"])}'}
    advice={'drink plenty of fluids and get proper rest':('भरपूर द्रव पदार्थ प्या आणि नीट विश्रांती घ्या.','भरपूर तरल चीजें पिएँ और आराम करें।'), 'drink plenty of fluids':('भरपूर द्रवपदार्थ प्या.','भरपूर तरल चीजें पिएँ।'), 'get proper rest':('पुरेशी विश्रांती घ्या.','अच्छे से आराम करें।')}
    extra=[]
    if instruction not in redundant:
        for part in re.split(r'\.\s+',instruction):
            part=norm(part)
            if part in redundant: continue
            if part not in advice: fail('additional instructions (correct transcription errors; unsupported free text must be verified, not deleted)')
            extra.append(advice[part][0 if mr else 1])
    if mr:
        return ' '.join([f'{name} {strength_text} हे औषध {freq_text} {timing_text} घ्या. प्रत्येक वेळी {dose_text} घ्या. हे औषध {dur_text} घ्या.',*extra])
    return ' '.join([f'{name} {strength_text} की दवाई {freq_text} {timing_text} लें। हर बार {dose_text} लें। यह दवाई {dur_text} तक लें।',*extra])

def build_instructions(meds, lang, include_greeting=True):
    if lang not in LANGS: raise ValueError('Unsupported language')
    if not meds: raise ValueError('No approved medications to speak')
    if lang=='en-IN':
        intro='Hello. Here are the instructions approved by your doctor.'
        rows=[f'{m["name"]}, {m["strength"]}. Take {m["dose"]}. Frequency: {m["frequency"]}. Timing: {m["timing"]}. Duration: {m["duration"]}. Additional instructions: {m["instructions"]}.' for m in meds]
        end='Ask your doctor if any instruction is unclear.'
    else:
        intro='नमस्कार. डॉक्टरांनी तुम्हाला औषधं कशी घ्यायची ते सांगितलं आहे.' if lang=='mr-IN' else 'नमस्ते। डॉक्टर ने दवाइयाँ कैसे लेनी हैं, यह बताया है।'
        rows=[localized(m,lang,i) for i,m in enumerate(meds,1)]
        end='काही समजलं नाही, तर तुमच्या डॉक्टरांना विचारा.' if lang=='mr-IN' else 'अगर कोई बात समझ न आए, तो अपने डॉक्टर से पूछें।'
    result='\n'.join(([intro] if include_greeting else [])+rows+[end])
    if lang != 'en-IN' and re.search(r'[A-Za-z]',result):
        raise ValueError('Regional voice text contains untranslated words. Verify the prescription and correct the unsupported fields.')
    return result


def regional_issues(meds, lang):
    """Non-deliverable preflight: report the first unsupported field in each row."""
    if lang not in LANGS: raise ValueError('Unsupported language')
    if lang == 'en-IN': return []
    issues=[]
    for i,med in enumerate(meds,1):
        try:
            localized(med,lang,i)
        except ValueError as exc:
            issues.append(str(exc).split(' Edit again')[0])
    return issues
