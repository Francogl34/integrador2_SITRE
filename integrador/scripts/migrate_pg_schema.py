import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app
from app.extensions import db
from sqlalchemy import text

def run_migration():
    app = create_app()
    with app.app_context():
        alter_statements = [
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS specialty VARCHAR(100);",
            "ALTER TABLE patient ADD COLUMN IF NOT EXISTS soaps_code VARCHAR(40);",
            "ALTER TABLE patient ADD COLUMN IF NOT EXISTS sus_code VARCHAR(40);",
            "ALTER TABLE patient ADD COLUMN IF NOT EXISTS otb_origin VARCHAR(100);",
            "ALTER TABLE patient ADD COLUMN IF NOT EXISTS consultation_reason VARCHAR(200);",
            "ALTER TABLE emergency_case ADD COLUMN IF NOT EXISTS referral_destination VARCHAR(100);",
            "ALTER TABLE emergency_case ADD COLUMN IF NOT EXISTS referral_reason VARCHAR(255);",
            "ALTER TABLE emergency_case ADD COLUMN IF NOT EXISTS referral_form_data TEXT;",
            "ALTER TABLE emergency_case ADD COLUMN IF NOT EXISTS assigned_specialty VARCHAR(100);",
            "ALTER TABLE emergency_case ADD COLUMN IF NOT EXISTS destination_area_code VARCHAR(30);",
            "ALTER TABLE emergency_case ADD COLUMN IF NOT EXISTS destination_area_name VARCHAR(150);",
            "ALTER TABLE alert ADD COLUMN IF NOT EXISTS target_doctor_id INTEGER;"
        ]
        with db.engine.connect() as conn:
            for st in alter_statements:
                conn.execute(text(st))
            conn.commit()
        print("Migracion de columnas para CSI Sarcobamba completada exitosamente.")

if __name__ == "__main__":
    run_migration()
