import unittest
from voice_text import build_instructions

class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.med = dict(name='Paracetamol', strength='500 mg', dose='1 tablet', frequency='twice daily', timing='after meals', duration='3 days', instructions='Take 1 tablet after meals.')
    def test_marathi(self):
        out=build_instructions([self.med],'mr-IN')
        for s in ('पॅरासिटामॉल','५०० मिलिग्रॅम','एक गोळी','दिवसातून दोन वेळा','जेवणानंतर','तीन दिवस'):
            self.assertIn(s,out)
    def test_hindi(self):
        out=build_instructions([self.med],'hi-IN')
        for s in ('पैरासिटामोल','५०० मिलीग्राम','एक गोली','दिन में दो बार','खाने के बाद','तीन दिन'):
            self.assertIn(s,out)
    def test_ambiguous_frequency(self):
        with self.assertRaises(ValueError): build_instructions([dict(self.med,frequency='2 times')],'mr-IN')
    def test_unknown_instruction(self):
        with self.assertRaises(ValueError): build_instructions([dict(self.med,instructions='Stop if rash appears')],'hi-IN')
    def test_no_medicines(self):
        with self.assertRaises(ValueError): build_instructions([],'mr-IN')
    def test_english_keeps_original(self):
        self.assertIn('Stop if rash appears',build_instructions([dict(self.med,instructions='Stop if rash appears')],'en-IN'))
