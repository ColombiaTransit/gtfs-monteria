import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from review_final_corridors import CASES,anchors,projected_via
from review_long_segments import line,build_road_index
A=[-75.88,8.75];B=[-75.875,8.75]
def road(cs):
    return {"type":"way","id":1,"tags":{"highway":"residential","oneway":"yes"},"geometry":[{"lon":p[0],"lat":p[1]} for p in cs]}
class FinalCorridorTests(unittest.TestCase):
    def test_scope(self):
        self.assertEqual(len(CASES),7)
        self.assertEqual(CASES[3,"B_to_A"][0][:2],(14012,15187))
    def test_anchor_bounds(self):
        g=line([A,B]);idx=build_road_index([road([A,B])])
        self.assertTrue(anchors(g,200,-1,idx))
        self.assertTrue(all(x["offset"]<=3 and x["d"]<200 for x in anchors(g,200,-1,idx)))
    def test_reverse_veto(self):
        g=line([A,B]);idx=build_road_index([road([B,A])])
        self.assertIsNone(projected_via(g,100,idx))
    def test_forward_via(self):
        g=line([A,B]);idx=build_road_index([road([A,B])])
        self.assertLess(projected_via(g,100,idx)["offset"],.001)
