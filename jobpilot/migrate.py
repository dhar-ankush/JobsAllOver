"""Copy an earlier personal tracker once. No tokens, settings files or browser sessions."""
from pathlib import Path
import sqlite3
import sys
import tempfile
from .storage import home, profile, settings, model


def transfer(original, destination):
    source=Path(original).expanduser().resolve()
    if source.is_dir():
        source=source/"private"/"live.sqlite3"
    if source.name!="live.sqlite3" or not source.is_file():
        raise ValueError("Select the old JobPilot project folder containing private/live.sqlite3.")
    target=Path(destination).expanduser().resolve()
    if target.exists():
        raise ValueError("The destination already contains a database. No data overwritten. Extract to a fresh folder.")
    target.parent.mkdir(exist_ok=True,parents=True,mode=0o700)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        tmpfile=Path(tmp)/"copy.sqlite3"
        src=sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)
        copy=sqlite3.connect(tmpfile)
        copy.row_factory=sqlite3.Row
        try:
            src.backup(copy)
            if copy.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                raise ValueError("SQLite integrity check failed.")
            profile(copy)
            settings(copy)
            count=0
            for row in copy.execute("SELECT * FROM jobs"):
                model(row)
                count+=1
            copy.execute("SELECT stamp FROM history LIMIT 1")
        finally:
            src.close()
            copy.close()
        # Exclusive creation protects an existing destination, including one created during backup.
        import shutil
        with tmpfile.open("rb") as data, target.open("xb") as out:
            shutil.copyfileobj(data,out)
        target.chmod(0o600)
    return count


def main():
    old=sys.argv[1] if len(sys.argv)>1 else input("Paste the full path of your old JobPilot folder and press Enter > ")
    if not old.strip():
        print("No folder selected.")
        return 1
    try:
        count=transfer(old.strip().strip('"'),home()/"live.sqlite3")
    except (ValueError,sqlite3.Error,OSError) as exc:
        print("Migration stopped.",exc if type(exc) is ValueError else type(exc).__name__)
        return 1
    print(f"Copied {count} jobs. Start JobPilot and review your profile and sources.")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
