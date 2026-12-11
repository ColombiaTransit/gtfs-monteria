import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from review_residual_cases import legal_anchor,anchor_options,sharp_turns,assess
from review_long_segments import build_road_index,line
A=[-75.88,8.75];B=[-75.875,8.75]
def road(id,cs,tags):
    return {"type":"way","id":id,"tags":{"highway":"residential",**tags},"geometry":[{"lon":p[0],"lat":p[1]} for p in cs]}
class ResidualTests(unittest.TestCase):
    def test_reverse_anchor_veto(self):
        index=build_road_index([road(1,[B,A],{"oneway":"yes"})])
        self.assertIsNone(legal_anchor(line([A,B]),100,index))
    def test_anchor(self):
        g=line([A,B]);index=build_road_index([road(1,[A,B],{"oneway":"yes"})])
        opts=anchor_options(g,200,0,-1,index)
        self.assertTrue(opts)
        self.assertTrue(all(x["offset"]<=3 and x["d"]<200 for x in opts))
    def test_reversal(self):
        self.assertTrue(sharp_turns(line([A,B,A])))
        self.assertFalse(sharp_turns(line([A,B])))
    def test_straight_assessment(self):
        index=build_road_index([road(1,[A,B],{"oneway":"yes"})])
        self.assertTrue(assess(line([A,B]),[A,B],60,index)["accepted"])
