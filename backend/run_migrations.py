#!/usr/bin/env python3
"""
Script to run Alembic migrations before starting the FastAPI backend.
This ensures the database schema is up to date.
"""

import os
import sys
import subprocess
import time
import re
import sqlalchemy as sa
from pathlib import Path


def mask_database_url(url):
    """Mask the password in a database connection URL for safe logging."""
    if not url:
        return url
    return re.sub(r"(://[^:]+):([^@]+)@", r"\1:MASKED_PASSWORD@", url)


def wait_for_database(max_retries=50, fixed_delay=0.2):
    """Wait for database to be available with fixed intervals (optimized for cold starts)"""
    print("Waiting for database to be available...")

    # Add the backend directory to Python path
    backend_dir = Path(__file__).parent
    sys.path.insert(0, str(backend_dir))

    # Create internal database URL for faster connection (bypass flycast proxy)
    database_url = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://divemap_user:divemap_password@localhost:3306/divemap",
    )
    if ".flycast" in database_url:
        internal_database_url = database_url.replace(".flycast", ".internal")
        print(
            f"🔧 Using internal database URL for faster connection: {mask_database_url(internal_database_url)}"
        )
        # Temporarily override DATABASE_URL for internal connection
        os.environ["DATABASE_URL"] = internal_database_url

    from app.database import engine

    for attempt in range(max_retries):
        try:
            # Try to connect to the database
            with engine.connect() as conn:
                conn.execute(sa.text("SELECT 1"))
            print("✅ Database is available!")
            return True
        except Exception as e:
            print(f"⏳ Database not ready (attempt {attempt + 1}/{max_retries}): {e}")
            if attempt < max_retries - 1:
                # Fixed interval: 0.2s between attempts (optimized for cold starts)
                # This provides the fastest possible detection for predictable database startup
                print(f"⏳ Waiting {fixed_delay}s before next attempt...")
                time.sleep(fixed_delay)

    print("❌ Database is not available after maximum retries")
    return False


def run_migrations():
    """Run Alembic migrations"""
    print("Running database migrations...")

    # Ensure we're using the internal database URL for migrations too
    database_url = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://divemap_user:divemap_password@localhost:3306/divemap",
    )
    if ".flycast" in database_url:
        internal_database_url = database_url.replace(".flycast", ".internal")
        print(
            f"🔧 Using internal database URL for migrations: {mask_database_url(internal_database_url)}"
        )
        os.environ["DATABASE_URL"] = internal_database_url

    try:
        # Run alembic upgrade head
        result = subprocess.run(
            ["alembic", "upgrade", "head"],
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            check=True,
        )
        print("✅ Migrations completed successfully!")
        print(result.stdout)

        # Get and display the current database revision
        try:
            current_rev = subprocess.run(
                ["alembic", "current"],
                cwd=Path(__file__).parent,
                capture_output=True,
                text=True,
                check=True,
            )
            # Format output to be cleaner (remove (head) if present for cleaner ID, or keep it)
            # Output format is usually: "revision_id (head)"
            rev_output = current_rev.stdout.strip()
            print(f"📌 Current Database Revision: {rev_output}")
        except subprocess.CalledProcessError:
            print("⚠️ Could not retrieve current revision ID")

        return True
    except subprocess.CalledProcessError as e:
        print("❌ Migration failed!")
        print(f"Error: {e}")
        print(f"stdout: {e.stdout}")
        print(f"stderr: {e.stderr}")
        return False
    except FileNotFoundError:
        print(
            "❌ Alembic not found. Make sure it's installed in the virtual environment."
        )
        return False


def sync_certifications_curriculum():
    """Sync certifications curriculum JSON with database"""
    print("📚 Syncing certifications curriculum data...")
    try:
        from app.database import SessionLocal
        from scripts.populate_refined_certifications import populate_certifications

        db = SessionLocal()
        stats = populate_certifications(db)
        db.close()
        print(f"✅ Certifications curriculum synchronized: {stats}")
        return True
    except Exception as e:
        print(f"⚠️ Warning: Could not synchronize certifications curriculum: {e}")
        return False


def main():
    """Main function to run migrations"""
    print("🚀 Starting database migration process...")

    # Wait for database to be available
    if not wait_for_database():
        sys.exit(1)

    # Run migrations
    if not run_migrations():
        sys.exit(1)

    # Sync certifications curriculum idempotently
    sync_certifications_curriculum()

    print("✅ Database migration process completed successfully!")


if __name__ == "__main__":
    main()
