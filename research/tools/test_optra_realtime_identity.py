import unittest
from research.tools.audit_optra_realtime_identity import index, table


class IdentityTests(unittest.TestCase):
    def test_index_rejects_duplicate_ids(self):
        with self.assertRaises(ValueError):
            index([{"trip_id": "t"}, {"trip_id": "t"}], "trip_id")

    def test_csv_keeps_leading_zero_and_stop_id(self):
        self.assertEqual(table(b"stop_id,stop_code\nP001,0001\n"), [{"stop_id": "P001", "stop_code": "0001"}])

    def test_index_does_not_merge_direction_variants(self):
        rows = [{"route_id": "L05-R1", "route_short_name": "D1"},
                {"route_id": "L05-R2", "route_short_name": "D1"}]
        self.assertEqual(set(index(rows, "route_id")), {"L05-R1", "L05-R2"})


if __name__ == "__main__":
    unittest.main()
