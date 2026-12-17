"""Focused tests for the shared BHS / passenger-security keyword matcher."""
import unittest

from bhs_keywords import match


class BhsKeywordTests(unittest.TestCase):
    def test_bhs_strong_term(self):
        self.assertTrue(match("Supply of baggage handling system at the airport"))

    def test_sorter_and_tilt_tray(self):
        self.assertTrue(match("Replacement of tilt-tray sorter at terminal"))

    def test_arabic_bhs_term(self):
        self.assertTrue(match("توريد سيور الأمتعة لمطار"))

    def test_weak_conveyor_needs_airport_context(self):
        self.assertTrue(match("Replacement of conveyor at terminal"))
        self.assertFalse(match("Conveyor belt for mining project"))

    def test_short_eds_token_does_not_match_needs(self):
        self.assertFalse(match("Tender needs consultant for airport"))
        self.assertTrue(match("Supply of EDS at airport"))

    def test_passenger_security_body_scanner(self):
        self.assertTrue(match("Security Body scanner for Airport Security"))
        self.assertTrue(match("Supply of X-ray machine for airport terminal"))

    def test_medical_scanner_is_dropped(self):
        self.assertFalse(match("Supply of X-ray machine for dental clinic"))

    def test_baggage_trolley_is_dropped(self):
        self.assertFalse(match("Baggage trolley service at airport"))

    def test_cybersecurity_is_dropped(self):
        self.assertFalse(match("Cybersecurity assessment for airport"))

    def test_check_in_counter_weak_term(self):
        self.assertTrue(match("Rehabilitation of check-in counters at airport"))

    def test_check_in_counters_with_spaces(self):
        self.assertTrue(match("Rehabilitation of Check In Counters at Salalah Airport"))

    def test_security_access_cards_are_dropped(self):
        self.assertFalse(match("Procurement of Security Control Access Cards"))

    def test_antivirus_security_system_is_dropped(self):
        self.assertFalse(match("Renewal of Licenses for Protecting Servers, Security Systems, and Anti-Virus Programs"))

    def test_scan_word_alone_is_not_enough(self):
        self.assertFalse(match("Calibration of Airport T3 Scan Online Analysers"))

    def test_unodc_security_equipment_is_dropped(self):
        self.assertFalse(match("Supply of Security Detection Equipment to UNODC in Beirut"))
    def test_etd_electricity_substation_is_dropped(self):
        self.assertFalse(match("Maintenance of Lighting and LV Installations in ETD Facilities"))
        self.assertFalse(match("Retrofitting of AVR panel in ETD Substations"))
        self.assertTrue(match("Supply of ETD at airport security checkpoint"))

    def test_bone_density_xray_is_dropped(self):
        self.assertFalse(match("Supply of X-ray machine to measure bone density at health center"))


if __name__ == "__main__":
    unittest.main()
