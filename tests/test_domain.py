import unittest
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from garage.domain import repair_total, valid_slot


class BusinessRules(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 14, 8, tzinfo=timezone.utc)

    def test_booking_window(self):
        for days, expected in [(0, False), (1, True), (90, True), (91, False)]:
            with self.subTest(days=days):
                self.assertEqual(valid_slot(self.now + timedelta(days=days), self.now), expected)

    def test_slot_precision(self):
        slot = self.now + timedelta(hours=1)
        for value in [slot.replace(minute=10), slot.replace(tzinfo=None), slot.replace(microsecond=1)]:
            with self.subTest(value=value):
                self.assertFalse(valid_slot(value, self.now))

    def test_total_with_parts(self):
        self.assertEqual(repair_total(Decimal("1500.40"), [(2, Decimal("104.95"))]), Decimal("1710.30"))

    def test_total_without_parts(self):
        self.assertEqual(repair_total(Decimal("10.50"), []), Decimal("10.50"))
