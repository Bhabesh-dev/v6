import requests, time, statistics, matplotlib.pyplot as plt

def run():
    reads, writes = [], []
    for _ in range(30):
        t0 = time.time()
        requests.get("http://127.0.0.1:5000/api/v1/data/trades_50k?page=1&size=50")
        reads.append((time.time() - t0)*1000)
        
        t0 = time.time()
        requests.post("http://127.0.0.1:5000/api/v1/data/trades_50k/draft-edit", json={"row_id": "1", "status": "DRAFT"})
        writes.append((time.time() - t0)*1000)
        
    plt.subplots(figsize=(8, 5))[1].bar(['Reads (Arrow)', 'Writes (SQLite)'], [statistics.mean(reads), statistics.mean(writes)], color=['#2ecc71', '#3498db'])
    plt.savefig('cqrs_performance.png')
    print("Graph saved to cqrs_performance.png")

if __name__ == "__main__": run()