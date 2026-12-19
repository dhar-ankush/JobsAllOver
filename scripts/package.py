"""Build a source archive from an explicit allowlist. Never include runtime databases or tokens."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import argparse

ROOT = Path(__file__).resolve().parent.parent
PATTERNS = [".gitignore", "README.md", "*.cmd", "*.ps1", "requirements*.txt",
            "jobpilot/*.py","jobpilot/web/*.js","jobpilot/web/*.css","jobpilot/web/*.html",
            "jobpilot/web/*.svg","docs/*.md","tests/test_*.py","tests/__init__.py","tests/*.test.cjs",
            "examples/jobs.csv","examples/alerts.eml","examples/profile.json","examples/jobs.json",
            "scripts/Prepare.cmd","scripts/package.py"]

if __name__ == "__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--personal",action="store_true",help="Include private/profile.json. Keep the resulting ZIP private.")
    args=cli.parse_args()
    out=ROOT.parent/("JobPilot-AI-1.6-Personal.zip" if args.personal else "JobPilot-AI-1.6-Source.zip")
    paths=sorted({p for pattern in PATTERNS for p in ROOT.glob(pattern) if p.is_file()})
    if args.personal:
        paths.append(ROOT/"private"/"profile.json")
    with ZipFile(out,"w",compression=ZIP_DEFLATED) as f:
        for p in paths:
            if p.is_symlink() or not p.resolve().is_relative_to(ROOT):
                raise ValueError("Refusing a linked path")
            f.write(p, "JobPilot-AI-1.6/"+p.relative_to(ROOT).as_posix())
    print(out)
