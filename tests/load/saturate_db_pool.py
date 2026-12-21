#!/usr/bin/env python3
"""Controlled local-only test for OrderFlow PostgreSQL pool saturation.

The API lab endpoint must be explicitly enabled. Keep it disabled in any
shared, staging, or production environment.
"""

import argparse
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def hold_connection(index: int, base_url: str, hold_seconds: float):
    url = f"{base_url.rstrip('/')}/_lab/db/hold?seconds={hold_seconds}"
    request = Request(url, data=b"", method="POST")
    started = time.perf_counter()

    try:
        with urlopen(request, timeout=hold_seconds + 5) as response:
            body = response.read().decode("utf-8", errors="replace")
            status = response.status
    except HTTPError as exc:
        status = exc.code
        body = exc.read().decode("utf-8", errors="replace")
    except (URLError, TimeoutError, OSError) as exc:
        status = 0
        body = str(exc)

    return {
        "request": index,
        "status": status,
        "latency_ms": (time.perf_counter() - started) * 1000,
        "body": body[:200],
    }


def main():
    parser = argparse.ArgumentParser(
        description="Deliberately hold OrderFlow DB pool connections to demonstrate queueing."
    )
    parser.add_argument("--requests", type=int, default=15)
    parser.add_argument("--concurrency", type=int, default=15)
    parser.add_argument("--hold-seconds", type=float, default=8.0)
    parser.add_argument("--url", default="http://localhost:8000")
    args = parser.parse_args()

    if args.requests < 1:
        parser.error("--requests must be at least 1")
    if not 1 <= args.concurrency <= 40:
        parser.error("--concurrency must be between 1 and 40")
    if not 0.1 <= args.hold_seconds <= 10:
        parser.error("--hold-seconds must be between 0.1 and 10")

    print(f"Target API:       {args.url}")
    print(f"Requests:         {args.requests}")
    print(f"Concurrency:      {args.concurrency}")
    print(f"Hold per request: {args.hold_seconds}s")
    print("Expected local lab pool: min 2, max 5, acquisition timeout 1s")
    print("Starting controlled pool saturation test...")

    results = []
    started = time.perf_counter()

    with ThreadPoolExecutor(max_workers=args.concurrency) as executor:
        futures = [
            executor.submit(
                hold_connection, index, args.url, args.hold_seconds
            )
            for index in range(1, args.requests + 1)
        ]
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
            print(
                f"request={result['request']:02d} "
                f"status={result['status']} "
                f"latency={result['latency_ms']:.0f}ms "
                f"{result['body']}"
            )

    elapsed = time.perf_counter() - started
    succeeded = sum(1 for item in results if item["status"] == 200)
    saturated = sum(1 for item in results if item["status"] == 503)
    other = len(results) - succeeded - saturated

    print("\n========== POOL SATURATION RESULTS ==========")
    print(f"Total requests:       {len(results)}")
    print(f"Connections acquired: {succeeded}")
    print(f"HTTP 503 responses:   {saturated}")
    print(f"Other errors:         {other}")
    print(f"Total duration:       {elapsed:.2f}s")
    if results:
        print(
            "Average latency:      "
            f"{sum(item['latency_ms'] for item in results) / len(results):.0f}ms"
        )
    print("=============================================")
    print(
        "A controlled number of 503 responses is expected in this exercise: "
        "it proves the pool's timeout and overload protection are active."
    )


if __name__ == "__main__":
    main()
