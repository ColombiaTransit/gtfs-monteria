import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from unittest.mock import patch
from finalize_geometry import qa_exception
from review_long_segments import line
A=[-75.88,8.75];B=[-75.875,8.75]
class FinalGeometryTests(unittest.TestCase):
    def qa(self,kind,**changes):
        base={"snap_m":[.1,.2],"deviation_m":52.3,"length_ratio":1,"backward_m":0,"aligned_pct":100,"road_counts":{"forward":55},"sharp_turns":[]}
        with patch("finalize_geometry.assess",return_value={**base,**changes}):
            return qa_exception(line([A,B]),[A,B],60,None,kind)["accepted"]
    def test_sabanal(self):
        self.assertTrue(self.qa("sabanal"))
        self.assertFalse(self.qa("sabanal",deviation_m=56))
        self.assertFalse(self.qa("sabanal",aligned_pct=98))
        self.assertFalse(self.qa("sabanal",road_counts={"reverse":1}))
    def test_terminal(self):
        self.assertTrue(self.qa("santa_in",deviation_m=4,snap_m=[1,3.72]))
        self.assertFalse(self.qa("santa_in",deviation_m=4,snap_m=[3.72,1]))
        self.assertTrue(self.qa("santa_out",deviation_m=4,snap_m=[3.72,1]))
        self.assertFalse(self.qa("santa_out",deviation_m=4,snap_m=[5.1,1]))
