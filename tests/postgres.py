import os
import secrets
import socket
import subprocess
import time
from pathlib import Path


def isolated_postgres(test_class, root, env):
    """Create and stop a disposable cluster without using an existing database."""
    binaries = Path(env["GARAGE_TEST_PG_BIN"])
    data = root / "pgdata"
    data.mkdir(mode=0o700)
    password = secrets.token_urlsafe(32)
    password_file = root / "initial-password"
    password_file.write_text(password, encoding="ascii")
    try:
        subprocess.run([str(binaries / "initdb"), "-D", str(data), "-U", "garage_test",
                        "--pwfile", str(password_file), "-A", "scram-sha-256",
                        "--no-locale", "-E", "UTF8"], check=True, stdout=subprocess.DEVNULL)
    finally:
        password_file.unlink(missing_ok=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    command = [str(binaries / "postgres"), "-D", str(data), "-h", "127.0.0.1", "-p", str(port)]
    if os.name != "nt":
        command.extend(["-k", str(root)])
    log_path = root / "pg.log"
    with log_path.open("wb") as log:
        proc = subprocess.Popen(command, stdout=log, stderr=log)
    def stop():
        if proc.poll() is None:
            subprocess.run([str(binaries / "pg_ctl"), "-D", str(data), "-w", "stop", "-m", "fast"],
                           check=True, stdout=subprocess.DEVNULL)
        proc.wait(timeout=15)
    test_class.addClassCleanup(stop)
    for _ in range(100):
        if proc.poll() is not None:
            raise RuntimeError(log_path.read_text(encoding="utf-8", errors="replace"))
        with socket.socket() as sock:
            if sock.connect_ex(("127.0.0.1", port)) == 0:
                break
        time.sleep(0.1)
    else:
        raise RuntimeError("Временный сервер PostgreSQL не запустился")
    env.update(POSTGRES_DB="postgres", POSTGRES_USER="garage_test", POSTGRES_PASSWORD=password,
               POSTGRES_HOST="127.0.0.1", POSTGRES_PORT=str(port))
