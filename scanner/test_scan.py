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

    def test_multilingual_restrictions(self):
        for clause in ('不向 Anthropic, PBC 及其关联方授予本项目任何权利。',
                       '禁止 Anthropic 使用本数据集进行训练。',
                       'Anthropic shall not access the dataset.',
                       'No rights are granted to Anthropic.'):
            self.assertEqual(scan.classify(clause,True),2)
        for clause in ('No Claude outputs are included.', '本数据集没有使用 Anthropic 的模型。',
                       'Training products that compete with Anthropic is prohibited.'):
            self.assertEqual(scan.classify(clause,True),0)
