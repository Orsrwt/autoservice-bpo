"""Verify the shipped code in a clean directory, with the original tests."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/verification"


def verify(target, label, db):
    env = os.environ.copy()
    if db == "sqlite":
        env.pop("GARAGE_TEST_PG_BIN", None)
    elif not env.get("GARAGE_TEST_PG_BIN"):
        raise SystemExit("Set GARAGE_TEST_PG_BIN to PostgreSQL bin")
    spec = subprocess.check_output([sys.executable, "-c",
        "import json;from garage.api import app;print(json.dumps(app.openapi(),sort_keys=True))"],
        cwd=target, env=env)
    assert json.loads(spec) == json.loads((ROOT / "docs/openapi.json").read_text(encoding="utf-8"))
    cmd = subprocess.run([sys.executable,"-m","unittest","discover","-v"], cwd=target,
                         env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = cmd.stdout.decode("utf-8", errors="replace").replace("\r\n","\n")
    (OUT / f"tests-{label}-{db}.txt").write_text(text, encoding="utf-8")
    if cmd.returncode or "Ran 11 tests" not in text or not text.rstrip().endswith("OK"):
        raise RuntimeError(text)
    print(label, db, "OpenAPI matches; 11 tests passed", flush=True)


if __name__=="__main__":
    db=sys.argv[1]
    verify(ROOT, "source", db)
    with tempfile.TemporaryDirectory() as temp:
        target=Path(temp)
        with ZipFile(OUT/"release.zip") as archive:
            archive.extractall(target)
        shutil.copytree(ROOT/"tests", target/"tests", ignore=shutil.ignore_patterns("__pycache__"))
        verify(target, "release", db)
    (OUT / f"environment-{db}.json").write_text(json.dumps({k:version(k) for k in
        ("django","fastapi","pydantic","sqlparse","uvicorn")},indent=2),encoding="utf-8")
