"""Time added to each tool call: a full /evaluate round trip, as the SDK makes it.

SURAKSHA_API_KEY=... uv run python scripts/benchmark.py [requests] [concurrency]
"""

import asyncio
import statistics
import sys
import time

from suraksha.sdk.client import SurakshaClient


async def main(total: int = 1000, concurrency: int = 1) -> None:
    client = SurakshaClient()
    action = {"agent_id": "bench", "session_id": "bench", "context": {}, "tool_name": "database_query"}
    action["args"] = {"query": "SELECT name FROM customers WHERE id = 1"}

    times: list[float] = []

    async def worker(count: int) -> None:
        for _ in range(count):
            start = time.perf_counter()
            result = await client.evaluate(**action)
            times.append((time.perf_counter() - start) * 1000)
            assert result["decision"] == "ALLOW"

    await client.evaluate(**action)  # warm up
    start = time.perf_counter()
    await asyncio.gather(*(worker(total // concurrency) for _ in range(concurrency)))
    elapsed = time.perf_counter() - start
    cuts = statistics.quantiles(times, n=100)
    print(
        f"{len(times)} calls, {concurrency} at a time: p50 {cuts[49]:.1f} ms, p95 {cuts[94]:.1f} ms, "
        f"p99 {cuts[98]:.1f} ms, {len(times) / elapsed:.0f} calls/s"
    )


if __name__ == "__main__":
    asyncio.run(main(*map(int, sys.argv[1:])))
