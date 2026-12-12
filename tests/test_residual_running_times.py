import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from review_residual_running_times import failure_class,review_parts,offset_qa
from shapely.geometry import LineString
from unittest.mock import patch
class ResidualTimingTests(unittest.TestCase):
    def part(self,checks):
        return {"from_m":100,"to_m":200,"accepted":False,"seconds":None,"attempts":[{"failed_checks":checks}]}
    def test_class(self):
        self.assertEqual(failure_class(self.part(["snap","via"])),"offset_only")
        self.assertEqual(failure_class(self.part(["deviation"])),"deviation_only")
        self.assertEqual(failure_class(self.part(["snap","length"])),"other")
    def test_preserve(self):
        old={"from_m":0,"to_m":100,"accepted":True,"seconds":20}
        bad=self.part(["snap"])
        new={**bad,"accepted":True,"seconds":15}
        parts,records=review_parts([old,bad],lambda p,k:[new])
        self.assertIs(parts[0],old)
        self.assertEqual(parts,[old,new])
        self.assertTrue(records[0]["recovered"])
    def test_no_missing_interval(self):
        with self.assertRaises(AssertionError):
            review_parts([self.part(["snap"])],lambda p,k:[{"from_m":110,"to_m":200,"accepted":True}])
    def test_offset_exception(self):
        base={"failed_checks":["snap","via"],"snap_m":[12,15],"via_max_distance_m":16,"via_ordered":True}
        g=LineString([(0,0),(100,0)])
        with patch("review_residual_running_times.line",return_value=g),patch("review_residual_running_times.road_samples",return_value=[{"status":"forward"}]*10),patch("review_residual_running_times.sharp_turns",return_value=[]):
            self.assertTrue(offset_qa(base,g,[],None,[{"offset_m":16}])["accepted"])
            for changes in ({"failed_checks":["length"]},{"snap_m":[21,0]},{"via_ordered":False},{"via_max_distance_m":21}):
                self.assertFalse(offset_qa({**base,**changes},g,[],None,[{"offset_m":16}])["accepted"])
    def test_reject_road_reverse(self):
        g=LineString([(0,0),(100,0)])
        qa={"failed_checks":["snap"],"snap_m":[12,1],"via_max_distance_m":12,"via_ordered":True}
        with patch("review_residual_running_times.line",return_value=g),patch("review_residual_running_times.road_samples",return_value=[{"status":"forward"}]*10+[{"status":"reverse"}]),patch("review_residual_running_times.sharp_turns",return_value=[]):
            self.assertFalse(offset_qa(qa,g,[],None,[{"offset_m":12}])["accepted"])
