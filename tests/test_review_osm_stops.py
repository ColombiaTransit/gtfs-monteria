import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from review_osm_stops import PassageIndex,classify,inventory
from review_long_segments import xy,ll
from shapely.geometry import Point
A=[-75.88,8.75];B=[-75.875,8.75]
def stop(side,offset=5):
    x,y=xy(A);u,v=xy(B)
    return ll(Point((x+u)/2,(y+v)/2+side*offset))
class StopReviewTests(unittest.TestCase):
    def test_inventory(self):
        rows=inventory([{"type":"node","id":1,"lat":8.75,"lon":-75.88,"tags":{"highway":"bus_stop"}},{"type":"node","id":2,"lat":8.75,"lon":-75.88,"tags":{"public_transport":"stop_position","bus":"yes"}},{"type":"way","id":3,"center":{"lat":8.75,"lon":-75.88},"tags":{"public_transport":"platform","bus":"yes"}}])
        self.assertEqual([x["kind"] for x in rows],["boarding_node","vehicle_position","boarding_area"])
    def test_unique(self):
        result,status=classify({"kind":"boarding_node"},{"A_to_B":PassageIndex([A,B]).passages(stop(-1)),"B_to_A":[]})
        self.assertEqual(status,"unique_passage_candidate")
        self.assertEqual(len(result),1)
    def test_left(self):
        result,status=classify({"kind":"boarding_node"},{"A_to_B":PassageIndex([A,B]).passages(stop(1)),"B_to_A":[]})
        self.assertEqual(status,"left_side_review")
        self.assertFalse(result)
    def test_repeated(self):
        hits=PassageIndex([A,B,A]).passages(stop(-1))
        self.assertEqual(len(hits),2)
        self.assertEqual(classify({"kind":"boarding_node"},{"A_to_B":hits})[1],"repeated_passage_review")
    def test_shared_centerline(self):
        self.assertEqual(classify({"kind":"boarding_node"},{"A_to_B":PassageIndex([A,B]).passages(stop(-1)),"B_to_A":PassageIndex([B,A]).passages(stop(-1))})[1],"ambiguous_pair_review")
    def test_opposing(self):
        p={"signed_offset_m":-4,"distance_m":4,"terminal_distance_m":100,"tangent":[1,0]}
        q={"signed_offset_m":10,"distance_m":10,"terminal_distance_m":100,"tangent":[-1,0]}
        self.assertEqual(classify({"kind":"boarding_node"},{"A_to_B":[p],"B_to_A":[q]})[1],"right_side_opposing_candidate")
        self.assertEqual(classify({"kind":"vehicle_position"},{"A_to_B":[p]})[1],"non_boarding_node_review")
