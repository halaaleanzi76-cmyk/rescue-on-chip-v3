"""Build deliverables 34 (complete source code as text) and 35 (project zip) from COMMITTED files only.

Uses `git ls-files` / `git archive`, so untracked secrets (.env.local), datasets kept outside the repo,
node_modules and virtual environments can never be included.
    python -m v4_eval.package
"""
import hashlib
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs" / "v4"
CODE = (".py", ".ts", ".tsx", ".js", ".mjs", ".css", ".html", ".ps1", ".toml", ".yml", ".yaml", ".sql", ".cfg")
SKIP = ("node_modules/", "/cache/", "evidence/", "package-lock", "pnpm-lock", ".min.")


def git(*a):
    return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, check=True).stdout


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    files = [f for f in git("ls-files").decode().splitlines()
             if f.endswith(CODE) and not any(s in f for s in SKIP)]
    txt = OUT / "34_COMPLETE_SOURCE_CODE.txt"
    with txt.open("w", encoding="utf-8", newline="\n") as fo:
        fo.write(f"Rescue-on-Chip V4 — complete source code (Research Use Only)\ncommit {head}\n{len(files)} files\n\n")
        for f in files:
            body = (ROOT / f).read_text(encoding="utf-8", errors="replace")
            fo.write(f"\n{'=' * 100}\nFILE: {f}\n{'=' * 100}\n{body}\n")
    z = OUT / "35_COMPLETE_PROJECT.zip"
    git("archive", "--format=zip", "--prefix=rescue-on-chip-v4/", "-o", str(z), "HEAD")
    for p in (txt, z):
        print(p.name, p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest())
    print("commit", head, "source files", len(files))


if __name__ == "__main__":
    main()
