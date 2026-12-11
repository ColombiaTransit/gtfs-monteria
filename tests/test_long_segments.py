import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from review_long_segments import build_road_index,road_samples,line,evaluate,route_url
A=[-75.88,8.75];B=[-75.875,8.75]
def road(tags):
    return {"type":"way","id":1,"tags":{"highway":"residential",**tags},"geometry":[{"lon":p[0],"lat":p[1]} for p in (A,B)]}
class LongSegmentTests(unittest.TestCase):
    def test_reverse_veto(self):
        index=build_road_index([road({"oneway":"yes"})])
        self.assertTrue(all(x["status"]=="reverse" for x in road_samples(line([B,A]),index)))
        self.assertFalse(evaluate(line([B,A]),[B,A],60,index)["accepted"])
    def test_lane(self):
        index=build_road_index([road({"oneway":"yes","busway:right":"lane"})])
        self.assertTrue(all(x["status"]=="forward" for x in road_samples(line([A,B]),index)))
    def test_conditional(self):
        index=build_road_index([road({"oneway":"yes","access:conditional":"no @ (Mo-Fr)"})])
        self.assertTrue(all(x["status"]=="conditional" for x in road_samples(line([A,B]),index)))
    def test_aligned(self):
        index=build_road_index([road({"oneway":"no"})])
        self.assertTrue(evaluate(line([A,B]),[A,B],60,index)["accepted"])
    def test_url(self):
        self.assertEqual(route_url("https://example.com/gh/info"),"https://example.com/gh/route")
