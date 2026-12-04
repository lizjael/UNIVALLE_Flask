import unittest
from availability import collect_views, PHYSICAL
VIEWS={k:k for k in (*PHYSICAL,'vertical','full')}
class AvailabilityTests(unittest.TestCase):
    def run_case(self,offline=(),fail=()):
        calls=[]
        def read(v):
            calls.append(v)
            if v in fail: raise TimeoutError()
            return []
        statuses=[dict(node=n,ok=n not in offline,data={k:[{'id':n}] for k in PHYSICAL},extra={},extra_errors=[]) for n in (1,2,3)]
        return calls,collect_views(statuses,VIEWS,read)
    def test_scz_down(self):
        calls,(g,sources,errors,_)=self.run_case((3,))
        self.assertEqual(calls,['vertical']); self.assertEqual(sources['academic'],'local_partial'); self.assertEqual(len(g['enroll']),2); self.assertNotIn('full',g); self.assertTrue(errors)
    def test_lpz_down(self):
        calls,(g,sources,errors,_)=self.run_case((2,))
        self.assertEqual(calls,[]); self.assertNotIn('vertical',g); self.assertEqual([r['nodo_origen'] for r in g['academic']],[1,3]); self.assertTrue(errors)
    def test_recovery(self):
        calls,(g,sources,errors,_)=self.run_case()
        self.assertEqual(len(calls),6); self.assertTrue(all(v=='central' for v in sources.values())); self.assertFalse(errors)
    def test_central_failure(self):
        calls,(g,sources,errors,_)=self.run_case(fail=('academic',))
        self.assertEqual(calls,['academic','vertical']); self.assertEqual(sources['academic'],'local_all'); self.assertNotIn('full',g)
    def test_all_down(self):
        calls,(g,sources,errors,_)=self.run_case((1,2,3)); self.assertFalse(calls); self.assertFalse(g); self.assertTrue(errors)
if __name__=='__main__': unittest.main()
