import unittest
from types import SimpleNamespace
from unittest.mock import patch
from a1its_schoolsports import education_bridge as bridge


class TestEducationIntegration(unittest.TestCase):
    def test_sync_participant_populates_student_and_guardian(self):
        participant = SimpleNamespace(
            student="EDU-STU-2027-0001",
            athlete_name="",
            guardian="",
            guardian_name="",
            guardian_email="",
            guardian_phone="",
        )

        def fake_exists(dt, name=None):
            return dt in ("Student", "Student Guardian", "Guardian")

        def fake_get_value(dt, filters, fieldname=None, order_by=None, as_dict=False):
            if dt == "Student":
                return "Thabo Mokoena"
            if dt == "Student Guardian":
                return "EDU-GRD-001"
            if dt == "Guardian":
                return {
                    "name": "EDU-GRD-001",
                    "guardian_name": "Naledi Mokoena",
                    "email_address": "naledi@example.co.za",
                    "mobile_number": "+27820001111",
                }
            return None

        mock_frappe = SimpleNamespace(
            db=SimpleNamespace(exists=lambda *a, **kw: True, get_value=fake_get_value)
        )

        with patch.object(bridge, "frappe", mock_frappe):
            bridge.sync_participant_with_education(participant)

        self.assertEqual(participant.athlete_name, "Thabo Mokoena")
        self.assertEqual(participant.guardian, "EDU-GRD-001")
        self.assertEqual(participant.guardian_name, "Naledi Mokoena")
        self.assertEqual(participant.guardian_email, "naledi@example.co.za")
        self.assertEqual(participant.guardian_phone, "+27820001111")


if __name__ == "__main__":
    unittest.main()
