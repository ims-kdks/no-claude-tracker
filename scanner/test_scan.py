import os, unittest
from unittest.mock import patch
os.environ.setdefault('TRACKER_URL','https://example.org')
import scan

class EvidenceTests(unittest.TestCase):
    def test_metadata(self):
        for name in ['MITNC','mitnc-1.0']:
            self.assertEqual(scan.declared({'cardData':{'license_name':name}},[],''),'metadata')
        self.assertIsNone(scan.declared({'cardData':{'license_name':'mitnc-strict-1.0'}},[],''))
    def test_gated(self):
        card='Additional license: [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE-MITNC)'
        self.assertIsNone(scan.declared({},[],card))
        self.assertIsNone(scan.declared({},['LICENSE-MITNC'],'No Claude models used.'))
        self.assertEqual(scan.declared({},['LICENSE-MITNC'],card),'indexed card')
    def test_file_failure(self):
        meta={'sha':'a'*40,'siblings':[{'rfilename':'LICENSE'},{'rfilename':'README.md'}]}
        with patch.object(scan,'now',1,create=True),patch.object(scan,'get',side_effect=[(meta,''),OSError(),'Licensed under MITNC']):
            row=scan.check(['org/sample',0,0,'LICENSE',0,True])
            self.assertEqual((row[1],row[5],row[10]),(1,False,'readme'))
