import os
import time
import numpy as np
import pandas as pd
import pyarrow as pa
from src.core.db import init_db
from src.core.models import DatasetRegistry
from src.core.di_container import DIContainer
import shutil

def _clean_slate():
    """Destroys the old catalog, state DB, and warehouse for a fresh start."""
    print("🧹 Wiping old data lake environment...")
    files_to_delete = ['lake_catalog.db', 'cqrs_state.db']
    for f in files_to_delete:
        if os.path.exists(f):
            os.remove(f)
            
    if os.path.exists('warehouse'):
        shutil.rmtree('warehouse')
    print("✨ Environment sanitized.")

# ==========================================
# 1. DEFINE THE WIDE ENTERPRISE SCHEMA (23 Columns)
# ==========================================
WIDE_SCHEMA = pa.schema([
    ("row_id", pa.string()), 
    ("tenant_id", pa.int32()), 
    
    # Categorical / Dimensions
    ("region", pa.string()), 
    ("status", pa.string()), 
    ("priority", pa.string()), 
    ("channel", pa.string()),
    ("category_a", pa.string()),
    ("category_b", pa.string()),
    ("currency", pa.string()),
    
    # Metrics / Financials
    ("metric_amount", pa.float64()), 
    ("metric_tax", pa.float64()), 
    ("metric_discount", pa.float64()), 
    ("metric_score", pa.float64()), 
    ("latency_ms", pa.int32()), 
    ("volume_count", pa.int32()),
    
    # Flags / Booleans
    ("flag_is_active", pa.bool_()), 
    ("flag_is_fraud", pa.bool_()), 
    ("flag_is_verified", pa.bool_()), 
    ("flag_has_errors", pa.bool_()), 
    ("flag_requires_sync", pa.bool_()),
    
    # Dates & Timestamps
    ("event_date", pa.date32()), 
    ("created_at", pa.timestamp('ms')), 
    ("updated_at", pa.timestamp('ms'))
])

def generate_wide_dataframe(num_rows: int) -> pd.DataFrame:
    """Generates synthetic enterprise data instantly using NumPy vectorization."""
    print(f"   [+] Compiling {num_rows:,} rows in memory...")
    
    # Base Timestamps
    now = pd.Timestamp.now()
    random_days = np.random.randint(0, 365, size=num_rows)
    random_seconds = np.random.randint(0, 86400, size=num_rows)
    
    df = pd.DataFrame({
        "row_id": [f"TRD-{uuid}" for uuid in range(1000000, 1000000 + num_rows)],
        "tenant_id": np.random.randint(1000, 9999, size=num_rows).astype(np.int32),
        
        "region": np.random.choice(["US-EAST", "US-WEST", "EU-CENTRAL", "APAC-SOUTH", "UK-LONDON"], size=num_rows),
        "status": np.random.choice(["SETTLED", "PENDING", "FAILED", "PROCESSING", "REJECTED"], size=num_rows),
        "priority": np.random.choice(["LOW", "MEDIUM", "HIGH", "CRITICAL"], size=num_rows),
        "channel": np.random.choice(["API", "WEB", "MOBILE", "BATCH", "PARTNER"], size=num_rows),
        "category_a": np.random.choice(["Retail", "Commercial", "Institutional"], size=num_rows),
        "category_b": np.random.choice(["Equities", "Derivatives", "FX", "Commodities"], size=num_rows),
        "currency": np.random.choice(["USD", "EUR", "GBP", "JPY", "INR"], size=num_rows),
        
        "metric_amount": np.round(np.random.uniform(10.0, 50000.0, size=num_rows), 2),
        "metric_tax": np.round(np.random.uniform(1.0, 5000.0, size=num_rows), 2),
        "metric_discount": np.round(np.random.uniform(0.0, 500.0, size=num_rows), 2),
        "metric_score": np.round(np.random.uniform(0.0, 100.0, size=num_rows), 4),
        "latency_ms": np.random.randint(10, 5000, size=num_rows).astype(np.int32),
        "volume_count": np.random.randint(1, 1000, size=num_rows).astype(np.int32),
        
        "flag_is_active": np.random.choice([True, False], size=num_rows, p=[0.9, 0.1]).astype(bool),
        "flag_is_fraud": np.random.choice([True, False], size=num_rows, p=[0.01, 0.99]).astype(bool),
        "flag_is_verified": np.random.choice([True, False], size=num_rows, p=[0.8, 0.2]).astype(bool),
        "flag_has_errors": np.random.choice([True, False], size=num_rows, p=[0.05, 0.95]).astype(bool),
        "flag_requires_sync": np.random.choice([True, False], size=num_rows, p=[0.1, 0.9]).astype(bool),
    })

    # Exact date/time alignment for PyArrow strict schema
    event_dates = pd.to_datetime(now.date()) - pd.to_timedelta(random_days, unit='D')
    df["event_date"] = event_dates.date 
    
    # FIX: Explicitly cast the Pandas datetime objects to milliseconds ([ms]) 
    # to perfectly match the PyArrow WIDE_SCHEMA definition.
    df["created_at"] = pd.Series(
        now - pd.to_timedelta(random_days, unit='D') - pd.to_timedelta(random_seconds, unit='s')
    ).astype('datetime64[ms]')
    
    df["updated_at"] = (
        df["created_at"] + pd.to_timedelta(np.random.randint(0, 3600, size=num_rows), unit='s')
    ).astype('datetime64[ms]')

    return df

def seed():
    _clean_slate() 
    t_start = time.time()
    print("🚀 Step 1: Initializing Relational State DB...")
    init_db()

    print("🧊 Step 2: Preparing Apache Iceberg Namespace...")
    iceberg = DIContainer.get_iceberg()
    try: 
        iceberg.create_namespace("default")
        print("   [+] Namespace 'default' created.")
    except Exception: 
        print("   [+] Namespace 'default' active.")

    # ==========================================
    # 3. GENERATE THE DATASET MATRIX
    # ==========================================
    dataset_sizes = [10_000, 50_000, 100_000, 250_000, 500_000]
    
    for size in dataset_sizes:
        table_name = f"enterprise_trades_{size // 1000}k"
        print(f"\n📦 Step 3: Provisioning Dataset: {table_name}")
        
        # 3A. Register in SQLite (Bypassing RegistryService to allow dynamic schemas)
        with DIContainer.get_db() as session:
            dataset = session.query(DatasetRegistry).filter_by(dataset_name=table_name).first()
            if not dataset:
                session.add(DatasetRegistry(dataset_name=table_name, partition_keys="region", primary_key="row_id"))
            else:
                dataset.partition_keys = "region"
                dataset.primary_key = "row_id"
        
        # 3B. Provision Iceberg Table
        try: 
            table = iceberg.create_table(f"default.{table_name}", schema=WIDE_SCHEMA)
            print(f"   [+] Iceberg Parquet metadata mapped.")
        except Exception as e:
            if "already exists" in str(e).lower():
                table = iceberg.load_table(f"default.{table_name}")
                print(f"   [+] Iceberg table located.")
            else:
                raise e

        # 3C. Generate & Write Data
        df = generate_wide_dataframe(size)
        arrow_table = pa.Table.from_pandas(df, schema=WIDE_SCHEMA)
        
        print(f"   [+] Committing Arrow bytes to Iceberg S3/Local Storage...")
        table.overwrite(arrow_table)
        print(f"   ✅ Success: {size:,} records merged.")

    t_end = time.time()
    print(f"\n🎉 Total Seeding Complete! Over 910,000 wide records written in {t_end - t_start:.2f} seconds.")

if __name__ == "__main__":
    seed()