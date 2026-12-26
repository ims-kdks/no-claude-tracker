import os, unittest, json
from unittest.mock import patch
os.environ.setdefault('TRACKER_URL','https://example.org')
import incremental as inc

def item(repo,minute):
    return {'id':repo,'lastModified':f'2026-12-23T00:{minute:02}:00Z','tags':[],'description':'Plain dataset'}
def manifest(*names):
    return {'sha':'a'*40,'siblings':[{'rfilename':n} for n in names]},''
class IncrementalTests(unittest.TestCase):
    def setUp(self):
        self.start=1797985200000 # 2026-12-23 00:20 UTC
        self.end=self.start+600000
    def test_license_only_and_boundaries(self):
        window=inc.begin(self.start,self.end)
        recent=([item('future',31),item('org/plain',21),item('old',14)],'next')
        with patch.object(inc.audit,'request',side_effect=[recent,manifest('LICENSE','README.md'),'MIT + NO CLAUDE License\nAnthropic','plain README']) as read,inc.cf.ThreadPoolExecutor(1) as pool:
            inc.batch(window,pool,10)
            self.assertEqual(window['candidates'],['org/plain'])
            self.assertEqual(read.call_count,4)
            self.assertEqual(window['checked'],1)
            self.assertEqual(window['next'],'')
    def test_resume_mid_page(self):
        w=inc.begin(self.start,self.end)
        with patch.object(inc.audit,'request',side_effect=[([item('a',22),item('b',15)],'another'),manifest(),manifest(),([item('c',1)],'')]),inc.cf.ThreadPoolExecutor(1) as pool:
            inc.batch(w,pool,1)
            w=json.loads(json.dumps(w))
            self.assertEqual(w['pending'],['b'])
            inc.batch(w,pool,1)
            self.assertFalse(inc.progress(w)['complete'])
            inc.batch(w,pool,1)
            self.assertEqual(w['listed'],2)
            self.assertTrue(inc.progress(w)['complete'])
    def test_retry(self):
        coverage={'delta':self.start}
        with patch.object(inc.audit,'request',side_effect=[([item('a',23)],''),OSError(),manifest()]):
            inc.run(coverage,self.end,lambda *_:None,self.fail,[])
        self.assertEqual(coverage['incremental']['missingList'],0)
        self.assertEqual(coverage['delta'],self.end)
        self.assertNotIn('incrementalState',coverage)

    def test_exhausted_retries(self):
        coverage={'delta':self.start}
        with patch.object(inc.audit,'request',side_effect=[([item('a',23)],'')]+[OSError()]*4):
            inc.run(coverage,self.end,lambda *_:None,self.fail,[])
        status=coverage['incremental']
        self.assertEqual((status['checked'],status['unverified'],status['missingList']),(1,1,1))
        self.assertTrue(status['complete'])
        self.assertEqual(coverage['delta'],self.end)
