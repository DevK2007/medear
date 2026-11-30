import unittest
from server import extract, validate
class CoreTests(unittest.TestCase):
    def test_extraction(self):
        d=extract('Patient: Hello\nPatient: complaints: Headache\nPatient: diagnosis: fabricated\nDoctor: diagnosis: Pending evaluation')
        self.assertEqual(d['casual'],['Patient: Hello'])
        self.assertEqual(d['summary']['complaints'],'Headache')
        self.assertEqual(d['summary']['diagnosis'],'Pending evaluation')
    def test_no_patient_rx(self):
        self.assertEqual(extract('Patient: rx: A | B | C | D | E | F | G')['medications'],[])
    def test_incomplete(self):
        self.assertTrue(validate({'medications':[{'name':'Test'}]},{'allergies':[]}))
    def test_unstructured(self):
        self.assertEqual(extract('I have a fever')['summary']['diagnosis'],'')
    def test_doctor_rx(self):
        self.assertEqual(len(extract('Doctor: rx: A | B | C | D | E | F | G')['medications']),1)
if __name__=='__main__': unittest.main()
