import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from review_local_directions import label_agrees,forward_share,assemble,line,ll
from collections import Counter
class LocalDirectionTests(unittest.TestCase):
    def test_labels(self):
        self.assertTrue(label_agrees(6,"1.PEP UPB-EL PORTAL NS","A_to_B"))
        self.assertTrue(label_agrees(10,"2.EL CAMPANO-36K3 SN","B_to_A"))
        self.assertFalse(label_agrees(6,"1.PEP UPB-EL PORTAL NS","B_to_A"))
    def test_forward_share(self):
        self.assertAlmostEqual(forward_share(Counter(forward=98,reverse=2)),.98)
    def test_preserve_anchors(self):
        ref=line([[-75.88,8.75],[-75.875,8.75]])
        a,b=100,200
        cs=[ll(ref.interpolate(a)),ll(ref.interpolate(b))]
        out=line(assemble(ref,[(a,b,cs)]))
        self.assertLess(abs(ref.length-out.length),.001)
