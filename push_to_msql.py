import pandas as pd
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
import sys

# Load environment variables from .env file
load_dotenv()

# ── Config ──────────────────────────────────────────────
DB_USER     = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST     = os.getenv("DB_HOST")
DB_PORT     = int(os.getenv("DB_PORT", 3306))
DB_NAME     = os.getenv("DB_NAME")

# ── Engine ──────────────────────────────────────────────
try:
    # Connect WITHOUT specifying the database first
    base_engine = create_engine(
        f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/",
        echo=False
    )
    with base_engine.connect() as conn:
        conn.execute(text(f"CREATE DATABASE IF NOT EXISTS {DB_NAME}"))
        conn.commit()
    print(f"✓ Database '{DB_NAME}' ready")

    # Now connect to the actual database
    engine = create_engine(
        f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}",
        echo=False
    )
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    print("✓ Connected to MySQL")
except Exception as e:
    print(f"✗ Connection failed: {e}")
    sys.exit(1)

# ── Load CSVs ───────────────────────────────────────────
sellers = pd.read_csv("sellers.csv")
orders  = pd.read_csv("orders.csv")

# FIX: parse datetime columns explicitly (avoids object-type insertion errors)
for col in ["order_date", "dispatch_date", "delivery_date"]:
    orders[col] = pd.to_datetime(orders[col], errors="coerce")

# ── Push to MySQL ────────────────────────────────────────
try:
    # FIX: replace instead of append so re-runs don't duplicate data
    sellers.to_sql("sellers", engine, if_exists="replace", index=False)
    print(f"✓ Sellers inserted: {len(sellers)} rows")

    orders.to_sql("orders", engine, if_exists="replace", index=False)
    print(f"✓ Orders inserted:  {len(orders)} rows")

except Exception as e:
    print(f"✗ Insertion error: {e}")
    sys.exit(1)

# ── Add constraints after bulk load (faster than FK during load) ──
with engine.connect() as conn:
    try:
        conn.execute(text("ALTER TABLE sellers ADD PRIMARY KEY (seller_id);"))
        conn.execute(text("ALTER TABLE orders  ADD PRIMARY KEY (order_id);"))
        conn.execute(text("""
            ALTER TABLE orders
            ADD CONSTRAINT fk_seller
            FOREIGN KEY (seller_id) REFERENCES sellers(seller_id);
        """))
        conn.commit()
        print("✓ Primary keys and FK constraint applied")
    except Exception as e:
        # Constraints may already exist on re-run — safe to ignore
        print(f"  (Constraint note: {e})")

print("\n✓ All done — database ready for analysis.")