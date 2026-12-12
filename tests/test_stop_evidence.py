import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from review_stop_evidence import canonical,alias_keys,street_keys,bound_streets
def row(seq,anchor=None,street=None):
    return {"route_id":1,"direction_id":1,"sequence":seq,"api_stop_id":seq,"candidates":[],"alias_leads":[],"endpoint_leads":[] if anchor is None else [{"direction":"A_to_B","chainage_m":anchor}],"street_leads":{} if street is None else {"A_to_B":[{"chainage_m":d} for d in street]}}
class StopEvidenceTests(unittest.TestCase):
    def test_aliases(self):
        self.assertIn("universidad pontificia bolivariana",alias_keys(4,"UPB"))
        self.assertEqual(canonical("C.C. Buenavista"),"buenavista")
        self.assertNotIn("centro",alias_keys(13,"Centro"))
    def test_street_suffix(self):
        self.assertEqual(street_keys("KR3W"),{("carrera","3w")})
    def test_bracket(self):
        status,rs=bound_streets([row(1,100),row(2,street=[50,150,300]),row(3,200)])
        self.assertEqual(status,"ordered")
        self.assertEqual(rs[0]["status"],"unique_bracketed_junction")
        self.assertEqual(rs[0]["candidates"][0]["chainage_m"],150)
    def test_inversion(self):
        self.assertEqual(bound_streets([row(1,400),row(2,street=[200]),row(3,100)]),("anchor_order_conflict",[]))
    def test_no_bracket(self):
        self.assertEqual(bound_streets([row(1,100),row(2,street=[150])])[1][0]["status"],"missing_bracket")
