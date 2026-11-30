import unittest
from unittest.mock import patch
import ai, voice_preview

MED=dict(name='Paracetamol',strength='500 mg',dose='1 tablet',frequency='twice daily',timing='after meals',duration='3 days',instructions='Take 1 tablet after meals.')
SUMMARY=dict(complaints='Mujhe fever aur headache hai',duration='Three days',history='No other history stated',examination='Examination not recorded in this demo',diagnosis='Not established; further evaluation required',followup='Review after clinical assessment')

class ConversationalVoice(unittest.TestCase):
    def test_language_specific_prompt_and_facts(self):
        for lang, style, response in [('hi-IN','everyday Hindi','डॉक्टर ने आपको दवाई लेने की सलाह दी है।'),('mr-IN','everyday spoken Marathi','डॉक्टरांनी तुम्हाला औषध घेण्याचा सल्ला दिला आहे.')]:
            with patch.object(ai,'chat',return_value={'text':response}) as call:
                voice_preview.generate([MED],lang,use_ai=True,summary=SUMMARY)
                prompt,data=call.call_args.args
                self.assertIn(style,prompt)
                self.assertIn('retaining uncertainty',prompt)
                self.assertIn('Devanagari',prompt)
                self.assertEqual(data['clinical_summary']['diagnosis'],SUMMARY['diagnosis'])
                self.assertEqual(data['medications'][0],MED)
    def test_sample_conversation_is_natural(self):
        for lang, phrases in [('hi-IN', ['नमस्ते','बुखार और सिरदर्द','तीन दिनों','चेकअप','एक गोली','दिन में दो बार','खाने के बाद','तीन दिन तक','अभी पक्का नहीं']),('mr-IN',['नमस्कार','ताप आणि डोकेदुखी','तीन दिवसांपासून','चेकअप','एक गोळी','दिवसातून दोन वेळा','जेवणानंतर','ठरलेलं नाही'])]:
            text,_=voice_preview.generate([MED],lang,summary=SUMMARY)
            for phrase in phrases:self.assertIn(phrase,text)
            self.assertNotRegex(text,'[A-Za-z]')
            self.assertNotIn('अवधि:',text)
            self.assertNotIn('कालावधी:',text)
    def test_unknown_regional_field_cannot_be_guessed(self):
        with self.assertRaises(ValueError):voice_preview.generate([MED],'hi-IN',summary={**SUMMARY,'investigations':'CBC advised'})
