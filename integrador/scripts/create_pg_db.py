import os
from urllib.parse import urlparse
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from dotenv import load_dotenv

load_dotenv(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".env")))
db_url = os.environ.get("DATABASE_URL", "postgresql://postgres@127.0.0.1:5432/sitre_db")
parsed = urlparse(db_url)
target_db = (parsed.path or "/sitre_db").lstrip("/") or "sitre_db"

conn = psycopg2.connect(
    dbname="postgres",
    user=parsed.username or "postgres",
    password=parsed.password,
    host=parsed.hostname or "127.0.0.1",
    port=parsed.port or 5432,
)
conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
cur = conn.cursor()
cur.execute("SELECT 1 FROM pg_database WHERE datname=%s", (target_db,))
if not cur.fetchone():
    cur.execute(f'CREATE DATABASE "{target_db}"')
    print(f"Database {target_db} created successfully.")
else:
    print(f"Database {target_db} already exists.")
cur.close()
conn.close()

