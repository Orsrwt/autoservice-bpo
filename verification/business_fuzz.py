"""Randomized model and business-rule checks for the local garage package."""
import argparse
import hashlib
import json
import os
import random
import sys
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from garage.domain import repair_total, valid_slot
from garage.schemas import NewAppointment, NewPart

SEED = 72210017
BATCH = 256
UTC = timezone.utc
NOW = datetime(2026, 12, 14, 8, tzinfo=UTC)
CENT = Decimal("0.01")


def check_case(rng):
    base = rng.randint(1, 2000000)
    parts = []
    expected = base
    for index in range(rng.randrange(7)):
        qty = rng.randint(1, 100)
        cents = rng.randint(1, 250000)
        item = NewPart(name=f"Деталь {index + 1}", quantity=qty, unit_price=Decimal(cents) * CENT)
        parts.append((item.quantity, item.unit_price))
        expected += cents * qty
    if repair_total(Decimal(base) * CENT, parts) != Decimal(expected) * CENT:
        raise ValueError("Стоимость не совпала с расчётом в целых копейках")
    hour = rng.randint(-48, 2250)
    minute = rng.choice([0, 0, 0, 1, 15, 30, 59])
    offset = timezone(timedelta(minutes=rng.choice([-480, 0, 210, 330, 345, 420, 765])))
    slot = (NOW + timedelta(hours=hour, minutes=minute)).astimezone(offset)
    booking = NewAppointment(car_id=rng.randint(1, 900), service_id=rng.randint(1, 100), scheduled=slot.isoformat())
    allowed = 1 <= hour <= 2160 and minute == 0
    if valid_slot(booking.scheduled, NOW) != allowed:
        raise ValueError("Результат проверки срока записи не совпал с эталоном")


def write(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, default=36000)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.seconds <= 0:
        parser.error("seconds must be positive")
    args.out.mkdir(parents=True, exist_ok=True)
    status_path = args.out / "status.json"
    signature = hashlib.sha256(b"".join(p.read_bytes() for p in
        [Path(__file__), ROOT / "garage/domain.py", ROOT / "garage/schemas.py"])).hexdigest()
    state = {"started_utc": datetime.now(UTC).isoformat(), "target_seconds": args.seconds,
             "active_seconds": 0.0, "cases": 0, "batches": 0, "failures": 0, "seed": SEED,
             "source_sha256": signature, "status": "running", "pid": os.getpid()}
    if status_path.exists():
        old = json.loads(status_path.read_text(encoding="utf-8"))
        if (old["source_sha256"], old["target_seconds"]) != (signature, args.seconds):
            raise SystemExit("Контрольная точка относится к другому прогону")
        if old["status"] == "complete":
            return
        if old["status"] == "failed":
            raise SystemExit("Сохранён сбой. Для отдельного прогона укажите другой каталог")
        state.update(old, pid=os.getpid())
    def checkpoint():
        state["updated_utc"] = datetime.now(UTC).isoformat()
        write(status_path, state)
    checkpoint()
    previous_log = -1
    saved = time.monotonic()
    while state["active_seconds"] < args.seconds:
        start = time.monotonic()
        rng = random.Random(SEED + state["batches"])
        try:
            for index in range(BATCH):
                check_case(rng)
        except Exception as exc:
            state.update(status="failed", failures=1, batch_seed=SEED + state["batches"],
                         case_in_batch=index, error=f"{type(exc).__name__}: {exc}")
            checkpoint()
            raise
        # Count only time spent in batches. A suspended operating system cannot
        # earn hours of test time from a single delayed batch.
        state["active_seconds"] += min(time.monotonic() - start, 1.0)
        state["cases"] += BATCH
        state["batches"] += 1
        if time.monotonic() - saved >= 15:
            checkpoint()
            saved = time.monotonic()
            minute = int(state["active_seconds"] // 60)
            if minute != previous_log:
                with (args.out / "progress.jsonl").open("a", encoding="utf-8") as log:
                    log.write(json.dumps({k:state[k] for k in ("updated_utc","active_seconds","cases","failures")})+"\n")
                previous_log = minute
    state["status"] = "complete"
    checkpoint()


if __name__ == "__main__":
    main()
