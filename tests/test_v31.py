import unittest
from voice_text import build_instructions,regional_issues
class TestV31(unittest.TestCase):
    med=dict(name='paracetamol',strength='500mg',dose='1 tablet',frequency='twice daily',timing='after having food',duration='5 days',instructions='take paracetamol for 5 days twice daily after having food')
    def test_variant(self):
        for lang in ['mr-IN','hi-IN']:
            self.assertNotRegex(build_instructions([self.med],lang),'[A-Za-z]')
    def test_no_guess_bare_number(self):
        self.assertRaisesRegex(ValueError,'quantity AND unit',build_instructions,[dict(self.med,dose='1')],'mr-IN')
    def test_both_rows_flagged(self):
        ors=dict(name='ORS',strength='normal',dose='one per day',frequency='one',timing='before meal',duration='5 day',instructions='No additional instructions')
        issues=regional_issues([dict(self.med,dose='1'),ors],'mr-IN')
        self.assertEqual(len(issues),2)
        self.assertIn('Medicine 2: strength',issues[1])
    def test_unknown_instruction_stays_blocked(self):
        self.assertRaises(ValueError,build_instructions,[dict(self.med,instructions='take only if needed')],'mr-IN')
    def test_explicit_one_tablet(self):
        self.assertIn('एक गोळी',build_instructions([dict(self.med,dose='one tablet',instructions='')],'mr-IN'))
