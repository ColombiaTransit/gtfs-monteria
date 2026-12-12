import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from review_landmark_footprints import measure,direction_score
from shapely.geometry import LineString,Polygon,Point

class FootprintTests(unittest.TestCase):
    def test_large_site(self):
        g=LineString([(450000,960000),(451000,960000)])
        site=Polygon([(450200,960020),(450400,960020),(450400,960500),(450200,960500)])
        m=measure(g,site,"site")
        self.assertEqual(m["status"],"near_site")
        self.assertEqual(m["site_distance_m"],20)
        self.assertGreater(m["centroid_distance_m"],120)
        self.assertFalse(m["boarding_verified"])
    def test_far(self):
        g=LineString([(450000,960000),(451000,960000)])
        self.assertEqual(measure(g,Point(450500,961000),"point")["status"],"outside_shape_corridor")
    def test_adjacent_parking(self):
        g=LineString([(450000,960000),(451000,960000)])
        self.assertEqual(measure(g,Point(450500,960010),"adjacent_parking")["status"],"near_adjacent_parking_only")
    def test_direction(self):
        rows=[{"sequence":i,"candidates":[{"passages":{"A_to_B":[{"chainage_m":v,"distance_m":10}]}}]} for i,v in enumerate([100,300,200],1)]
        self.assertEqual(direction_score(rows,"A_to_B"),{"anchors":3,"inversions":1,"ordered_steps":1})
