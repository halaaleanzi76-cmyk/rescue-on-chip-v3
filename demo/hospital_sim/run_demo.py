"""One command for the live hospital demo (simulation environment, Research Use Only).

Starts, in order: the platform (via start.ps1 if it is not running; its API listens for DICOM as RESCUE_NODE:11112),
the hospital PACS (Orthanc, own config and storage under demo/hospital_sim/.orthanc, ports 4243 DICOM / 8043 web so it
never touches an Orthanc service installed on this machine), and the «سيرفر المستشفى» page that routes studies from the
PACS to the platform. Opens the platform and the hospital server page. Ctrl+C stops what it started.

    .venv\\Scripts\\python.exe demo\\hospital_sim\\run_demo.py
"""
from __future__ import annotations

import json
import shutil
import os
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNTIME = HERE / ".orthanc"
ORTHANC_DIRS = [Path(os.environ.get("ORTHANC_HOME", "")), Path(r"C:\Program Files\Orthanc Server")]


def up(url: str) -> bool:
    try:
        urllib.request.urlopen(url, timeout=1.5).read()
        return True
    except OSError:
        return False


def wait(url: str, seconds: float, what: str) -> None:
    t0 = time.time()
    while not up(url):
        if time.time() - t0 > seconds:
            raise SystemExit(f"{what} did not start ({url})")
        time.sleep(0.5)


UI_PLUGINS = ("OrthancExplorer2*.dll", "OrthancDicomWeb*.dll", "libStoneWebViewer*.dll")   # web UI + image viewer only


def orthanc_exe() -> tuple[Path, list[Path]]:
    for d in ORTHANC_DIRS:
        if d and (d / "Orthanc.exe").exists():
            plugins = [p for pat in UI_PLUGINS for p in (d / "Plugins").glob(pat)] if (d / "Plugins").exists() else []
            return d / "Orthanc.exe", plugins
    raise SystemExit("Orthanc.exe not found. Install Orthanc (default folder) or set ORTHANC_HOME.")


def write_config(plugins: list[Path]) -> Path:
    RUNTIME.mkdir(exist_ok=True)
    cfg = {
        "Name": "Simulated Hospital PACS (demo)",
        "DicomAet": "HOSPITAL_PACS", "DicomPort": 4243, "HttpPort": 8043,
        "StorageDirectory": (RUNTIME / "db").as_posix(), "IndexDirectory": (RUNTIME / "db").as_posix(),
        "RemoteAccessAllowed": False, "AuthenticationEnabled": False,
        "DicomModalities": {"rescue": ["RESCUE_NODE", "127.0.0.1", 11112], "cathlab": ["CATHLAB_01", "127.0.0.1", 11113]},
        "DicomAlwaysAllowStore": True, "DicomCheckCalledAet": False,
        "Plugins": [p.as_posix() for p in plugins],
        "OrthancExplorer2": {"Enable": True, "IsDefaultOrthancUI": True},
        "StableAge": 2,
    }
    p = RUNTIME / "orthanc.json"
    p.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    return p


def main() -> None:
    procs: list[subprocess.Popen] = []
    try:
        for attempt in range(3):           # the local database can need >10 s of crash recovery: retry start.ps1
            if up("http://127.0.0.1:8000/api/healthz"):
                break
            print(f"Starting the platform (start.ps1), attempt {attempt + 1}...")
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                            str(ROOT / "start.ps1"), "-NoBrowser"], cwd=ROOT, check=False)
            t0 = time.time()
            while time.time() - t0 < 20 and not up("http://127.0.0.1:8000/api/healthz"):
                time.sleep(1)
        wait("http://127.0.0.1:8000/api/healthz", 120, "Platform API")
        if not (HERE / "studies" / "index.json").exists():
            subprocess.run([sys.executable, str(HERE / "make_studies.py")], check=True)
        if not up("http://127.0.0.1:8043/system"):
            exe, plugins = orthanc_exe()
            if "--keep-archive" not in sys.argv and (RUNTIME / "db").exists():
                shutil.rmtree(RUNTIME / "db")       # every demo starts with an empty archive (demo storage only)
            cfg = write_config(plugins)
            log = open(RUNTIME / "orthanc.log", "w", encoding="utf-8")
            print("Starting the hospital PACS (Orthanc)...")
            procs.append(subprocess.Popen([str(exe), str(cfg)], cwd=str(exe.parent), stdout=log, stderr=subprocess.STDOUT))
            wait("http://127.0.0.1:8043/system", 60, "Orthanc")
        print("Starting the hospital server page...")
        procs.append(subprocess.Popen([sys.executable, str(HERE / "hospital_server.py")], cwd=str(HERE)))
        wait("http://127.0.0.1:8100/api/state", 60, "Hospital server page")
        webbrowser.open("http://localhost:5173")
        webbrowser.open("http://127.0.0.1:8100")
        print("Platform: http://localhost:5173   Hospital server: http://127.0.0.1:8100   PACS: http://127.0.0.1:8043   (Ctrl+C to stop)")
        while all(p.poll() is None for p in procs):
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            p.terminate()


if __name__ == "__main__":
    main()
