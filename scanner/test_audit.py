import os,unittest
from unittest.mock import patch
os.environ.setdefault('TRACKER_URL','https://example.org')
import audit

class AuditTests(unittest.TestCase):
    def test_resume(self):
        state={'processed':0,'hits':[]}
        page=([{'id':'one'},{'id':'two'}],'')
        repo=({'sha':'a'*40,'siblings':[{'rfilename':'LICENSE.md'}]},'')
        with patch.object(audit,'request',side_effect=[page,repo,'MIT + NO CLAUDE License\nAnthropic',repo,OSError()]),audit.cf.ThreadPoolExecutor(1) as pool:
            audit.step(state,pool,1)
            self.assertFalse(state['done'])
            self.assertEqual(state['pending'],['two'])
            audit.step(state,pool,1)
            self.assertTrue(state['done'])
            self.assertEqual(state['hits'],['one'])
            self.assertEqual((state['processed'],state['listed'],state['files'],state['unread']),(2,2,1,1))
    def test_failure(self):
        with patch.object(audit,'request',side_effect=OSError()):
            self.assertEqual(audit.inspect_repo('org/data')[0]['missingList'],1)

class HandoffTests(unittest.TestCase):
    def test_finished_never_restarts(self):
        with patch.object(audit,'checkpoint',return_value={'done':True}) as save:
            self.assertTrue(audit.run())
            save.assert_called_once_with()

    def test_continue_only_after_save(self):
        state={'processed':10,'pending':['first','second'],'next':'','hits':[]}
        with patch.dict(os.environ,{'SHORT_SEGMENT':'true'}),patch.object(audit,'checkpoint',side_effect=[state,{'done':False}]) as save,patch.object(audit,'step'):
            self.assertFalse(audit.run())
            self.assertEqual(save.call_count,2)

    def test_last_page(self):
        state={'processed':10,'pending':['last'],'next':'','hits':[]}
        with patch.object(audit,'checkpoint',side_effect=[state,{'done':True}]),patch.object(audit,'request',return_value=({'sha':'a'*40,'siblings':[]},'')):
            self.assertTrue(audit.run())
            self.assertEqual(state['processed'],11)
