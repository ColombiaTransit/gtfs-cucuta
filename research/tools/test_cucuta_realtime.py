import os
import unittest
from audit_cucuta_realtime import audit


@unittest.skipUnless(os.environ.get("CUCUTA_GTFS_ZIP"), "set CUCUTA_GTFS_ZIP to the pinned release ZIP")
class ReleaseAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = audit(os.environ["CUCUTA_GTFS_ZIP"])

    def test_release_identity(self):
        self.assertEqual(self.result["sha256"], "c90eb3ddf16b9524da55f0947440d3ef05465ec131269968f1db565f66b8ac27")

    def test_route_inventory(self):
        self.assertEqual(self.result["route_types"], {"3": 67})
        self.assertEqual(self.result["routes_without_short_name"], 67)
        self.assertEqual(self.result["routes_by_agency"]["corta-distancia"], 15)

    def test_trip_references(self):
        self.assertEqual(self.result["unmatched_trip_route_ids"], [])
        self.assertEqual(self.result["unmatched_frequency_trip_ids"], [])

    def test_frequency_service_and_timezone(self):
        self.assertEqual(self.result["frequency_exact_times"], {"0": 369})
        self.assertEqual(self.result["agency_timezones"], ["America/Bogota"])
