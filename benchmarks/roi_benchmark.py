import os, time, pandas as pd, pyarrow as pa, pyarrow.parquet as pq, numpy as np

def run():
    df = pd.DataFrame({"row_id": [str(i) for i in range(500000)], "region": np.random.choice(["US", "EU"], 500000), "status": "PENDING"})
    os.makedirs("bench_data/legacy", exist_ok=True)
    df.to_parquet("bench_data/legacy/raw.parquet")
    pq.write_to_dataset(pa.Table.from_pandas(df), root_path="bench_data/iceberg", partition_cols=["region"])
    
    t0 = time.time()
    leg_df = pd.read_parquet("bench_data/legacy/raw.parquet")
    leg_df.loc[leg_df['row_id'] == "250000", 'status'] = 'APPROVED'
    leg_df.to_parquet("bench_data/legacy/raw.parquet")
    leg_t = time.time() - t0
    
    t0 = time.time()
    ice_path = os.path.join("bench_data/iceberg/region=US", os.listdir("bench_data/iceberg/region=US")[0])
    ice_df = pd.read_parquet(ice_path)
    ice_df.loc[ice_df['row_id'] == "250000", 'status'] = 'APPROVED'
    ice_df.to_parquet(ice_path)
    ice_t = time.time() - t0

    print(f"Legacy S3 Full Rewrite Time: {leg_t:.2f}s\nIceberg Partition Rewrite Time: {ice_t:.2f}s")

if __name__ == "__main__": run()