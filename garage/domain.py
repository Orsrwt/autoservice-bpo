from datetime import timedelta, timezone
from decimal import Decimal


def valid_slot(value, now):
    if value.tzinfo is None or value.utcoffset() is None:
        return False
    if not now < value <= now + timedelta(days=90):
        return False
    utc = value.astimezone(timezone.utc)
    return (utc.minute, utc.second, utc.microsecond) == (0, 0, 0)


def repair_total(quoted_price, parts):
    return quoted_price + sum((quantity * price for quantity, price in parts), Decimal("0.00"))
