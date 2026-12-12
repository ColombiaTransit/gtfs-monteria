import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from build_editor_feed import model_at, offsets, sec, clock, HOLIDAYS, START, END

class EditorFeedTests(unittest.TestCase):
    def setUp(self):
        self.parts=[{"from_m":0,"to_m":1000,"model_seconds":100},
                    {"from_m":1000,"to_m":2000,"model_seconds":200}]
    def test_time_profile(self):
        self.assertEqual(model_at(self.parts,0),0)
        self.assertEqual(model_at(self.parts,500),50)
        self.assertEqual(model_at(self.parts,1500),200)
        self.assertEqual(model_at(self.parts,2000),300)
        with self.assertRaises(ValueError):model_at(self.parts,2001)
    def test_first_stop_and_dwell(self):
        rows=[{"chainage_m":500},{"chainage_m":1000},{"chainage_m":1500}]
        self.assertEqual(offsets(rows,self.parts,15),[(50,50),(100,115),(215,215)])
    def test_strictly_increasing_time(self):
        rows=[{"chainage_m":1},{"chainage_m":2},{"chainage_m":3}]
        self.assertEqual(offsets(rows,self.parts,15),[(1,1),(2,17),(18,18)])
    def test_extended_hour(self):
        self.assertEqual(clock(sec("25:10:30")),"25:10:30")
    def test_preview_calendar(self):
        self.assertEqual((END-START).days+1,90)
        self.assertEqual(HOLIDAYS,{dt.date(2026,12,25),dt.date(2027,1,1),dt.date(2027,1,11)})
    def test_python_holidays(self):
        try:import holidays
        except ImportError:self.skipTest("python-holidays not installed")
        cal=holidays.country_holidays("CO",years=[2026,2027])
        self.assertEqual({d for d in cal if START<=d<=END},HOLIDAYS)
