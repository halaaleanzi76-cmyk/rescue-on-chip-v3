"""One command for the live hospital demo (simulation environment, Research Use Only).

Starts, in order: the platform API (via start.ps1 if it is not running), the simulated hospital PACS (Orthanc,
its own config and storage under demo/hospital_sim/.orthanc, ports 4243 DICOM / 8043 web so it never touches an
Orthanc service installed on this machine), and the Rescue-on-Chip node with the live screen. Ctrl+C stops what
it started.

    .venv\\Scripts\\python.exe demo\\hospital_sim\\run_demo.py
"""
from __future__ import annotations

import json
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
        "LuaScripts": [(HERE / "autoroute.lua").as_posix()],
        "Plugins": [p.as_posix() for p in plugins],
        "OrthancExplorer2": {"Enable": True, "IsDefaultOrthancUI": True},
        "StableAge": 5,
    }
    p = RUNTIME / "orthanc.json"
    p.write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    return p


def main() -> None:
    procs: list[subprocess.Popen] = []
    try:
        if not up("http://127.0.0.1:8000/api/healthz"):
            print("Starting the platform (start.ps1)...")
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                            str(ROOT / "start.ps1"), "-NoBrowser"], cwd=ROOT, check=False)
            wait("http://127.0.0.1:8000/api/healthz", 180, "Platform API")
        if not (HERE / "studies" / "index.json").exists():
            subprocess.run([sys.executable, str(HERE / "make_studies.py")], check=True)
        if not up("http://127.0.0.1:8043/system"):
            exe, plugins = orthanc_exe()
            cfg = write_config(plugins)
            log = open(RUNTIME / "orthanc.log", "w", encoding="utf-8")
            print("Starting the hospital PACS (Orthanc)...")
            procs.append(subprocess.Popen([str(exe), str(cfg)], cwd=str(exe.parent), stdout=log, stderr=subprocess.STDOUT))
            wait("http://127.0.0.1:8043/system", 60, "Orthanc")
        print("Starting the Rescue-on-Chip node...")
        procs.append(subprocess.Popen([sys.executable, str(HERE / "rescue_node.py")], cwd=str(HERE)))
        wait("http://127.0.0.1:8100/api/health", 60, "Rescue node")
        webbrowser.open("http://127.0.0.1:8100")
        print("Live screen: http://127.0.0.1:8100   PACS: http://127.0.0.1:8043   (Ctrl+C to stop)")
        while all(p.poll() is None for p in procs):
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for p in procs:
            p.terminate()


if __name__ == "__main__":
    main()
