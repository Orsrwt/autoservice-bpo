"""Assemble the local coursework. On Windows --watch resumes interrupted runs."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/"docs/verification/fuzz"
OUT=ROOT.parent/"BPO_delivery"
LINK=Path(tempfile.gettempdir())/"BPO_Autoservice_2026"
PY=Path.home()/".cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe"


def state():
    return json.loads((RUN/"status.json").read_text(encoding="utf-8"))


def copy_atomic(src,dst):
    scratch=dst.with_suffix(dst.suffix+".part")
    shutil.copyfile(src,scratch)
    os.replace(scratch,dst)


def package():
    OUT.mkdir(exist_ok=True)
    LINK.mkdir(exist_ok=True)
    subprocess.run([str(PY),"verification/documents.py",str(OUT)],cwd=ROOT,check=True)
    path=OUT/"Autoservice_BPO.zip"
    temp=path.with_suffix(".part")
    with ZipFile(temp,"w",ZIP_DEFLATED) as z:
        for folder in ("garage","tests","verification","docs"):
            for f in sorted((ROOT/folder).rglob("*")):
                if f.is_file() and "__pycache__" not in f.parts and f.suffix not in (".tmp",".pyc",".lock") and f.name not in ("worker-error.txt","monitor.json","monitor-error.txt"):
                    z.write(f,"autoservice/"+f.relative_to(ROOT).as_posix())
        for name in ("manage.py","requirements.txt","requirements-postgres.txt","README.md",".gitignore"):
            z.write(ROOT/name,"autoservice/"+name)
        for name in ("Autoservice_PZ.docx","Autoservice_TZ.docx"):
            z.write(OUT/name,"documents/"+name)
    with ZipFile(temp) as z:
        if z.testzip() is not None:
            raise RuntimeError("Архив не прошёл проверку CRC")
    os.replace(temp,path)
    for name in ("Autoservice_PZ.docx","Autoservice_TZ.docx","Autoservice_BPO.zip"):
        copy_atomic(OUT/name,LINK/name)


def record(status, **extra):
    tmp=RUN/"monitor.tmp"
    tmp.write_text(json.dumps({"status":status,"pid":os.getpid(),"utc_epoch":time.time(),**extra}),encoding="utf-8")
    os.replace(tmp,RUN/"monitor.json")


def worker_alive(s):
    import ctypes
    from ctypes import wintypes
    from datetime import datetime
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.OpenProcess.restype=wintypes.HANDLE
    handle=kernel.OpenProcess(0x1000,False,s["pid"])
    if not handle:
        if ctypes.get_last_error()==5:
            return True
        return False
    try:
        h=wintypes.HANDLE(handle)
        code=wintypes.DWORD()
        if not kernel.GetExitCodeProcess(h,ctypes.byref(code)) or code.value!=259:
            return False
        times=[wintypes.FILETIME() for _ in range(4)]
        if not kernel.GetProcessTimes(h,*(ctypes.byref(x) for x in times)):
            return True
        started=((times[0].dwHighDateTime<<32)+times[0].dwLowDateTime)/10000000-11644473600
        return started <= datetime.fromisoformat(s["updated_utc"]).timestamp()+1
    finally:
        kernel.CloseHandle(wintypes.HANDLE(handle))


def watch():
    import msvcrt
    with (RUN/"monitor.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        while True:
            s=state()
            if s["status"]=="failed":
                record("failed",reason=s.get("error"))
                return 1
            if s["status"]=="complete":
                if s["active_seconds"]<36000 or s["failures"]:
                    raise ValueError("Недостаточная длительность или есть расхождения")
                subprocess.run([sys.executable,"verification/release_tests.py","sqlite"],cwd=ROOT,check=True)
                subprocess.run([sys.executable,"verification/acceptance.py","docs/verification/acceptance-final.json"],cwd=ROOT,check=True)
                if os.environ.get("GARAGE_TEST_PG_BIN"):
                    subprocess.run([sys.executable,"verification/release_tests.py","postgres"],cwd=ROOT,check=True)
                package()
                record("complete",cases=s["cases"],active_seconds=s["active_seconds"])
                return 0
            if not worker_alive(s):
                with (RUN/"worker-error.txt").open("ab") as err:
                    subprocess.Popen([sys.executable,"verification/business_fuzz.py","--out",str(RUN)],
                        cwd=ROOT,stdout=subprocess.DEVNULL,stderr=err,
                        creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
            record("monitoring",last_cases=s["cases"])
            time.sleep(45)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--watch",action="store_true")
    if parser.parse_args().watch:
        try:
            sys.exit(watch())
        except Exception as exc:
            record("failed",reason=str(exc))
            raise
    else:
        package()
