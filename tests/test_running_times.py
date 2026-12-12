import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from review_running_times import partition,summarize
from shapely.geometry import LineString
class TimingTests(unittest.TestCase):
    def test_partition(self):
        chunks=partition(2010)
        self.assertEqual(len(chunks),3)
        self.assertEqual(chunks[0][0],0)
        self.assertEqual(chunks[-1][1],2010)
        self.assertTrue(all(b-a<=1000 for a,b in chunks))
    def test_incomplete(self):
        g=LineString([(0,0),(100,0)])
        r=summarize(g,[{"from_m":0,"to_m":50,"accepted":True,"seconds":12},{"from_m":50,"to_m":100,"accepted":False,"seconds":None}])
        self.assertEqual(r["coverage_pct"],50)
        self.assertIsNone(r["running_seconds"])
    def test_complete(self):
        g=LineString([(0,0),(100,0)])
        r=summarize(g,[{"from_m":0,"to_m":100,"accepted":True,"seconds":20}])
        self.assertEqual(r["running_seconds"],20)
        self.assertTrue(r["complete"])
if __name__=="__main__":unittest.main()
