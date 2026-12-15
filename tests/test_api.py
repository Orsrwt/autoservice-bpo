import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

from tests.postgres import isolated_postgres


class ApiScenario(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        env = os.environ.copy()
        env.pop("POSTGRES_DB", None)
        env["GARAGE_DB"] = str(Path(cls.temp.name) / "test.sqlite3")
        if env.get("GARAGE_TEST_PG_BIN"):
            isolated_postgres(cls, Path(cls.temp.name), env)
        cls.password = secrets.token_urlsafe(16)
        env["GARAGE_TEST_PASSWORD"] = cls.password
        root = Path(__file__).resolve().parents[1]
        def manage(*command):
            subprocess.run([sys.executable, "manage.py", *command], cwd=root, env=env,
                           check=True, stdout=subprocess.DEVNULL)
        manage("migrate", "--noinput")
        manage("shell", "-c", "from django.contrib.auth.hashers import make_password; "
               "from garage.models import Account; import os; "
               "Account.objects.create(login='chief',role='admin',"
               "password_hash=make_password(os.environ['GARAGE_TEST_PASSWORD']))")
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        cls.url = f"http://127.0.0.1:{port}"
        proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "garage.api:app", "--port", str(port),
                                 "--log-level", "warning"], env=env, cwd=root)
        def stop():
            proc.terminate()
            proc.wait(timeout=10)
        cls.addClassCleanup(stop)
        for _ in range(150):
            if proc.poll() is not None:
                raise RuntimeError("API завершилось до запуска")
            try:
                if cls.call("GET", "/services")[0] == 200:
                    return
            except URLError:
                time.sleep(0.1)
        raise RuntimeError("API не запустилось")

    @classmethod
    def call(cls, method, path, body=None, token=None):
        status, data, _ = cls.exchange(method, path, body, token)
        return status, data

    @classmethod
    def exchange(cls, method, path, body=None, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        request = Request(cls.url + path, method=method, headers=headers,
                          data=None if body is None else json.dumps(body).encode())
        try:
            response = build_opener(ProxyHandler({})).open(request, timeout=15)
        except HTTPError as exc:
            response = exc
        with response:
            payload = response.read()
            return response.status, json.loads(payload) if payload else None, response.headers

    def check(self, code, method, path, body=None, token=None):
        actual, result = self.call(method, path, body, token)
        self.assertEqual(actual, code, (method, path, result))
        return result

    def auth(self, name):
        credentials = {"login": name, "password": self.password}
        return self.check(200, "POST", "/auth/login", credentials)["access_token"]

    def customer(self, name):
        self.check(201, "POST", "/auth/register", {"login": name, "password": self.password})
        return self.auth(name)

    def test_authentication(self):
        self.check(401, "GET", "/me")
        self.check(401, "POST", "/auth/login", {"login": "absent", "password": self.password})
        self.check(422, "POST", "/auth/register", {"login": "extra", "password": self.password, "role": "admin"})
        token = self.customer("session_test")
        self.check(409, "POST", "/auth/register", {"login": "session_test", "password": self.password})
        self.assertEqual(self.check(200, "GET", "/me", token=token)["role"], "client")
        self.check(403, "GET", "/reports/workload", token=token)
        self.check(204, "POST", "/auth/logout", token=token)
        self.check(401, "GET", "/me", token=token)

    def test_private_response_cache(self):
        credentials = {"login": "chief", "password": self.password}
        status, body, headers = self.exchange("POST", "/auth/login", credentials)
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Cache-Control"), "no-store")
        status, _, headers = self.exchange("GET", "/me", token=body["access_token"])
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Cache-Control"), "no-store")

    def test_repair_lifecycle(self):
        chief = self.auth("chief")
        owner, other = self.customer("owner"), self.customer("neighbor")
        workers = []
        for login in ["worker_a", "worker_b"]:
            profile = self.check(201, "POST", "/staff", {"login": login, "password": self.password, "role": "mechanic"}, chief)
            workers.append((profile["id"], self.auth(login)))
        worker_id, worker = workers[0]
        self.assertEqual(len(self.check(200, "GET", "/mechanics", token=chief)), 2)
        car = self.check(201, "POST", "/cars", {"vin": "JTDBR32E720123456", "model": "Corolla"}, owner)["id"]
        self.assertEqual(len(self.check(200, "GET", "/cars", token=owner)), 1)
        self.check(404, "GET", f"/cars/{car}", token=other)
        tariff = {"name": "Диагностика", "price": "1500.40"}
        service = self.check(201, "POST", "/services", tariff, chief)["id"]
        self.check(200, "GET", f"/services/{service}")
        slot = (datetime.now(timezone.utc) + timedelta(days=1)).replace(minute=0, second=0, microsecond=0)
        booking = {"car_id": car, "service_id": service, "scheduled": slot.isoformat()}
        self.check(404, "POST", "/appointments", booking, other)
        with ThreadPoolExecutor(max_workers=2) as pool:
            attempts = list(pool.map(lambda _: self.call("POST", "/appointments", booking, owner), range(2)))
        self.assertEqual(sorted(code for code, _ in attempts), [201, 409])
        first = next(data["id"] for code, data in attempts if code == 201)
        self.check(200, "POST", f"/appointments/{first}/cancel", token=owner)
        appt = self.check(201, "POST", "/appointments", booking, owner)["id"]
        self.check(200, "PUT", f"/services/{service}", {**tariff, "price": "3000.00", "active": False}, chief)
        self.assertEqual(self.check(200, "GET", "/services"), [])
        self.assertEqual(len(self.check(200, "GET", "/admin/services", token=chief)), 1)
        self.check(404, "GET", f"/appointments/{appt}", token=other)
        self.assertEqual(len(self.check(200, "GET", "/appointments", token=owner)), 2)
        assign = {"mechanic_id": worker_id}
        order = self.check(201, "POST", f"/appointments/{appt}/accept", assign, chief)["id"]
        self.check(200, "GET", f"/cars/{car}", token=worker)
        self.check(404, "GET", f"/cars/{car}", token=workers[1][1])
        self.check(409, "POST", f"/appointments/{appt}/accept", assign, chief)
        self.check(409, "POST", f"/appointments/{appt}/cancel", token=owner)
        path = f"/orders/{order}"
        self.assertEqual(len(self.check(200, "GET", "/orders", token=worker)), 1)
        self.check(404, "POST", path + "/start", token=workers[1][1])
        self.check(409, "POST", path + "/finish", token=worker)
        self.check(200, "POST", path + "/start", token=worker)
        self.check(409, "POST", path + "/finish", token=worker)
        self.check(200, "PUT", path + "/diagnosis", {"text": "Изношен крепёж"}, worker)
        part = {"name": "Крепёж", "quantity": 2, "unit_price": "104.95"}
        removed = self.check(201, "POST", path + "/parts", part, worker)["id"]
        self.check(204, "DELETE", path + f"/parts/{removed}", token=worker)
        self.check(201, "POST", path + "/parts", part, worker)
        self.assertEqual(len(self.check(200, "GET", path + "/parts", token=owner)), 1)
        self.check(200, "POST", path + "/finish", token=worker)
        self.check(409, "POST", path + "/parts", part, worker)
        expected = Decimal("1710.30")
        order_card = self.check(200, "GET", path, token=owner)
        self.assertEqual(Decimal(str(order_card["total"])), expected)
        history = self.check(200, "GET", f"/cars/{car}/history", token=owner)
        self.assertEqual(history[0]["status"], "completed")
        self.assertEqual(Decimal(str(history[0]["total"])), expected)
        report = self.check(200, "GET", "/reports/completed", token=chief)
        self.assertEqual(report["count"], 1)
        self.assertEqual(Decimal(str(report["total"])), expected)
        self.assertEqual(self.check(200, "GET", "/reports/workload", token=chief)[0]["count"], 1)
