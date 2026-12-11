import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from shapely.geometry import LineString,Point
from audit_direction_geometry import assess_line,audit_pair,marker
class DirectionTests(unittest.TestCase):
    def test_reverse(self):
        a,b=Point(0,0),Point(200,0)
        self.assertEqual(assess_line(LineString([(200,0),(0,0)]),a,b)["direction"],"B_to_A")
    def test_ambiguous(self):
        a,b=Point(0,0),Point(200,0)
        self.assertEqual(assess_line(LineString([(100,0),(100,10)]),a,b)["direction"],"unresolved")
    def test_marker_missing(self):
        with self.assertRaises(ValueError):marker("unknown",[("Terminal",Point(0,0))])
    def test_paired(self):
        row={"api_route_id":"2","route_name":"Test","endpoint_a":"A","endpoint_b":"B"}
        p=[("A",Point(0,0)),("B",Point(1000,0))]
        r,_=audit_pair(row,[("one",LineString([(0,0),(1000,0)])),("two",LineString([(1000,0),(0,0)]))],p)
        self.assertTrue(r["paired_orientation"])
        self.assertFalse(r["eligible_for_gtfs"])
    def test_tambo(self):
        row={"api_route_id":"14","route_name":"Tambo","endpoint_a":"A","endpoint_b":"B"}
        p=[("A",Point(0,0)),("B",Point(14193,0))]
        r,_=audit_pair(row,[("one",LineString([(0,0),(0,514),(14193,514),(14193,0)])),("two",LineString([(0,0),(14193,0)]))],p)
        self.assertTrue(r["paired_orientation"])
        self.assertTrue(r["lines"][1]["reversed"])
