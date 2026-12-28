"""Measure response times of the main read endpoints on a running, seeded installation.

Usage: PLANNER_PASSWORD=... python scripts/api_latency.py http://localhost:8080 [--requests 200]
"""

import argparse
import os
import statistics
import time
from concurrent.futures import ThreadPoolExecutor

import httpx


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("url")
    parser.add_argument("--requests", type=int, default=200)
    parser.add_argument("--parallel", type=int, default=10)
    args = parser.parse_args()

    with httpx.Client(base_url=f"{args.url}/api/v1", timeout=30) as client:
        login = {"username": "planner", "password": os.environ["PLANNER_PASSWORD"]}
        token = client.post("/auth/login", json=login).raise_for_status().json()["access_token"]
        client.headers["Authorization"] = f"Bearer {token}"
        # The largest scenario is the hardest case for every endpoint.
        scenario = max(client.get("/scenarios").json(), key=lambda s: s["zones"] or 0)
        paths = {
            "Scenario list": "/scenarios",
            "Dashboard": f"/dashboard?scenario_id={scenario['id']}",
            "Demand zones": f"/datasets/{scenario['dataset_id']}/zones",
            "Coverage (PostGIS)": f"/scenarios/{scenario['id']}/coverage?radius_km=5",
            "Resources": f"/scenarios/{scenario['id']}/resources",
            "Comparison": f"/scenarios/{scenario['id']}/comparison",
        }

        def timed(path: str) -> float:
            start = time.perf_counter()
            client.get(path).raise_for_status()
            return (time.perf_counter() - start) * 1000

        print(f"{scenario['zones']} zones, {args.requests} requests each, {args.parallel} in parallel")
        print("| Endpoint | Median ms | 95th percentile ms | Maximum ms |\n|---|---|---|---|")
        with ThreadPoolExecutor(args.parallel) as pool:
            for name, path in paths.items():
                times = sorted(pool.map(timed, [path] * args.requests))
                p95 = times[int(0.95 * len(times)) - 1]
                print(f"| {name} | {statistics.median(times):.0f} | {p95:.0f} | {times[-1]:.0f} |")


if __name__ == "__main__":
    main()
