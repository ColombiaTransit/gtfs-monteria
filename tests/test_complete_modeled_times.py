import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from complete_modeled_times import neighbor_estimate,complete_direction
class ModeledTimingTests(unittest.TestCase):
    def test_capped(self):
        parts=[{"from_m":0,"to_m":100,"accepted":True,"seconds":6},
               {"from_m":100,"to_m":160,"accepted":False,"seconds":None},
               {"from_m":160,"to_m":260,"accepted":True,"seconds":9}]
        self.assertAlmostEqual(neighbor_estimate(parts,1)["model_seconds"],7.2)
        r=complete_direction({"parts":parts,"complete":False,"running_seconds":None})
        self.assertEqual(r["modeled_running_seconds"],22.2)
        self.assertFalse(r["complete"])
        self.assertFalse(r["parts"][1]["accepted"])
        self.assertIsNone(r["parts"][1]["seconds"])
    def test_slow_neighbor(self):
        parts=[{"from_m":0,"to_m":100,"accepted":True,"seconds":24},
               {"from_m":100,"to_m":160,"accepted":False,"seconds":None}]
        self.assertAlmostEqual(neighbor_estimate(parts,1)["model_seconds"],14.4)
    def test_long_gap_rejected(self):
        with self.assertRaises(ValueError):neighbor_estimate([{"from_m":0,"to_m":126,"accepted":False}],0)
    def test_no_evidence(self):
        with self.assertRaises(ValueError):neighbor_estimate([{"from_m":0,"to_m":60,"accepted":False}],0)
