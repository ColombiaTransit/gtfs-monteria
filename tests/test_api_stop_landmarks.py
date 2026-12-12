import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from review_api_stop_landmarks import norm,street_tokens,exact_landmark_key,road_junctions,candidates,landmark_index,nearby_passages
from review_long_segments import line,xy
from shapely.geometry import Point
A=[-75.88,8.75];B=[-75.875,8.75]
def road(id,name,ns,cs):
    return {"type":"way","id":id,"tags":{"highway":"residential","name":name},"nodes":ns,"geometry":[{"lon":p[0],"lat":p[1]} for p in cs]}
class LandmarkTests(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(norm("C.C. Alamedas"),"centro comercial alamedas")
        self.assertEqual(street_tokens("DG12 con KR27"),(("diagonal","12"),("carrera","27")))
        self.assertIsNone(exact_landmark_key("Centro"))
    def test_junction(self):
        c=[-75.875,8.755]
        roads=[road(1,"Calle 41",[1,2],[A,B]),road(2,"Carrera 4",[2,3],[B,c])]
        opts,kind=candidates("CL41 con KR4",{},road_junctions(roads))
        self.assertEqual(len(opts),1)
        self.assertEqual(opts[0]["osm_id"],"node/2")
        self.assertEqual(candidates("KR4",{},road_junctions(roads))[0],[])
    def test_landmark(self):
        idx=landmark_index([{"type":"node","id":1,"lon":A[0],"lat":A[1],"tags":{"name":"Centro Comercial Alamedas","shop":"mall"}}])
        self.assertEqual(candidates("C.C. Alamedas",idx,{})[0][0]["osm_id"],"node/1")
        self.assertFalse(candidates("Alamedas",idx,{})[0])
    def test_repeated_passages(self):
        p=Point(xy([-75.8775,8.75]))
        self.assertEqual(len(nearby_passages(line([A,B,A]),p,20)),2)
    def test_distinct_crossing_nodes(self):
        c=[-75.875,8.755]
        roads=[road(1,"Calle 41",[1,2],[A,B]),road(2,"Carrera 4",[4,3],[B,c])]
        self.assertFalse(candidates("CL41 con KR4",{},road_junctions(roads))[0])
