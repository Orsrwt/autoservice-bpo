import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from pydantic import ValidationError

from garage.api import bookings, cars, orders
from garage.domain import valid_slot
from garage.schemas import Assign, NewAppointment, NewPart


class ReviewRegressions(unittest.TestCase):
    def test_unrecognized_role_has_empty_scope(self):
        account = SimpleNamespace(role="retired")
        for scope in (bookings, cars, orders):
            with self.subTest(scope=scope.__name__):
                self.assertEqual(list(scope(account)), [])

    def test_foreign_keys_require_json_integers(self):
        slot = "2026-12-15T12:00:00Z"
        for schema, fields in [(Assign, {"mechanic_id": True}),
                               (NewAppointment, {"car_id": True, "service_id": 1, "scheduled": slot}),
                               (NewAppointment, {"car_id": 1, "service_id": True, "scheduled": slot})]:
            with self.subTest(fields=fields), self.assertRaises(ValidationError):
                schema(**fields)

    def test_quantity_requires_json_integer(self):
        with self.assertRaises(ValidationError):
            NewPart(name="Крепёж", quantity=True, unit_price="104.95")
        self.assertEqual(NewPart(name="Крепёж", quantity=2, unit_price="104.95").quantity, 2)

    def test_calendar_limits_return_outside_booking_window(self):
        now = datetime.now(timezone.utc)
        for value in (datetime.min.replace(tzinfo=timezone(timedelta(hours=2))),
                      datetime.max.replace(tzinfo=timezone(timedelta(hours=-2)))):
            self.assertFalse(valid_slot(value, now))
