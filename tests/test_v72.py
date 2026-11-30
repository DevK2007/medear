import unittest
from unittest.mock import patch
import voice_preview, ai

class V72(unittest.TestCase):
    def test_marathi_dengue_terms(self):
        text='तुमच्या Dengue NS1 रिपोर्टमध्ये डेंग्यू आढळला आहे. डॉक्टरांनी CBC टेस्ट करायला सांगितली आहे. Paracetamol 500 mg आणि ORS याबद्दल डॉक्टरांच्या सूचना ऐका.'
        out=voice_preview.check_text(text,'mr-IN')
        for term in ('डेंग्यू','एनएस वन','सीबीसी','पॅरासिटामॉल 500 मिलिग्रॅम','ओआरएस'): self.assertIn(term,out)
    def test_hindi_common_terms(self):
        out=voice_preview.check_text('आपको बुखार है। डॉक्टर ने CBC report और Paracetamol 500 mg के बारे में बताया है।','hi-IN')
        self.assertIn('पैरासिटामोल 500 मिलीग्राम',out)
        self.assertIn('सीबीसी रिपोर्ट',out)
    def test_unknown_brand_preserved(self):
        out=voice_preview.check_text('तुम्हाला डॉक्टरांनी दिलेल्या औषधाची माहिती नीट ऐका. डॉक्टरांनी Calpol हे नाव सांगितलं आहे.','mr-IN')
        self.assertIn('Calpol',out)
    def test_english_prose_rejected(self):
        for text in ['Take your medicine every day after food.', 'नमस्कार. Take your medicine every day after food.']:
            with self.assertRaisesRegex(ValueError,'not fully localized'): voice_preview.check_text(text,'mr-IN')
    def test_ai_approved_text_preserves_numbers(self):
        med=dict(name='Paracetamol',strength='500 mg',dose='1 tablet',frequency='twice daily',timing='after meals',duration='3 days',instructions='')
        with patch.object(ai,'chat',return_value={'text':'डॉक्टरांनी Paracetamol 500 mg ची एक गोळी दिवसातून दोन वेळा जेवणानंतर तीन दिवस घ्यायला सांगितली आहे.'}):
            r=voice_preview.prepare('p1',[med],'mr-IN','',True)
            self.assertIn('500 मिलिग्रॅम',r['text'])
            self.assertEqual(r['text'],voice_preview.verify(r['token'],'p1',[med],'mr-IN','')['text'])
