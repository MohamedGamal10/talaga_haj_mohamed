"""Build a legacy-shaped SQLite file from parity/schema.sql plus one fixture: python build_db.py DB FIXTURE."""
import sqlite3
import sys
from pathlib import Path

parity = Path(__file__).resolve().parents[2] / "parity"
db, fixture = Path(sys.argv[1]), sys.argv[2]
db.unlink(missing_ok=True)
con = sqlite3.connect(db)
con.executescript((parity / "schema.sql").read_text(encoding="utf-8"))
con.executescript((parity / "fixtures" / f"{fixture}.sql").read_text(encoding="utf-8"))
con.commit()
con.close()
