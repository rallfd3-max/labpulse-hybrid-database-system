"""Bounded real HTTP load and raw percentile results. No invented metrics."""

import asyncio
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
import httpx
from dotenv import load_dotenv
from redis import Redis

root = Path(__file__).resolve().parents[1]
load_dotenv(root / ".env")
base = os.environ.get("BENCH_BASE_URL", "http://127.0.0.1:8000/api/v1")


def summarize(rows):
    values = sorted(r["ms"] for r in rows)
    return {
        "requests": len(rows),
        "p50_ms": round(values[len(values) // 2], 2),
        "p95_ms": round(values[min(len(values) - 1, int(len(values) * 0.95))], 2),
        "statuses": {
            str(s): sum(r["status"] == s for r in rows)
            for s in set(r["status"] for r in rows)
        },
        "raw": rows,
    }


async def main():
    async with httpx.AsyncClient(
        base_url=base,
        timeout=60,
        trust_env=False,
        limits=httpx.Limits(max_connections=100, max_keepalive_connections=100),
    ) as c:
        r = await c.post(
            "/auth/login",
            json={"username": "admin", "password": os.environ["DEMO_PASSWORD"]},
        )
        r.raise_for_status()
        headers = {"Authorization": "Bearer " + r.json()["access_token"]}
        eq = (await c.get("/equipment", headers=headers)).json()["data"][0]

        async def query(path, body=None):
            start = time.perf_counter()
            res = (
                await c.get(path, headers=headers)
                if body is None
                else await c.post(
                    path,
                    headers={"X-API-Key": os.environ["SIMULATOR_API_KEY"]},
                    json=body,
                )
            )
            return {
                "ms": round((time.perf_counter() - start) * 1000, 3),
                "status": res.status_code,
                "cache": res.json().get("cache"),
            }

        results = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "concurrency": 100,
            "environment": "local Windows Docker databases + API; bounded workload, not a production capacity claim",
        }
        cache = Redis.from_url("redis://localhost:6379/0")
        reads0 = int(cache.get("cache:database_reads") or 0)
        cold = []
        for _ in range(20):
            cache.delete("dashboard:summary")
            cold.append(await query("/dashboard/summary"))
        results["cold_cache"] = summarize(cold)
        results["cold_cache"]["database_reads"] = (
            int(cache.get("cache:database_reads") or 0) - reads0
        )
        reads0 = int(cache.get("cache:database_reads") or 0)
        hot = []
        for _ in range(20):
            hot.append(await query("/dashboard/summary"))
        results["hot_cache"] = summarize(hot)
        results["hot_cache"]["database_reads"] = (
            int(cache.get("cache:database_reads") or 0) - reads0
        )
        results["queries_100_concurrent"] = summarize(
            await asyncio.gather(*(query("/equipment") for _ in range(100)))
        )

        def payload():
            return {
                "event_id": "bench-" + uuid4().hex,
                "equipment_id": eq["id"],
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "temperature": 45,
                "power": 500,
                "vibration": 1,
                "runtime_hours": 100,
                "source": "SIMULATED",
            }

        results["ingest_100_concurrent"] = summarize(
            await asyncio.gather(
                *(query("/telemetry/ingest", payload()) for _ in range(100))
            )
        )
        batch = [payload() for _ in range(1000)]
        response = await c.post(
            "/telemetry/ingest",
            headers={"X-API-Key": os.environ["SIMULATOR_API_KEY"]},
            json=batch,
        )
        results["batch_1000"] = {"status": response.status_code, **response.json()}
        if response.status_code != 202 or response.json().get("accepted") != 1000:
            raise RuntimeError("Batch acceptance counters incorrect")
        out = root / "docs/evidence/benchmark.json"
        out.parent.mkdir(exist_ok=True, parents=True)
        out.write_text(
            json.dumps(results, ensure_ascii=False, indent=2), encoding="utf8"
        )
        print(
            json.dumps(
                {
                    k: {a: b for a, b in v.items() if a != "raw"}
                    if isinstance(v, dict)
                    else v
                    for k, v in results.items()
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        if any(
            r["status"] >= 400
            for k, v in results.items()
            if isinstance(v, dict)
            for r in v.get("raw", [])
        ):
            raise RuntimeError("Load test contained unsuccessful requests")


if __name__ == "__main__":
    asyncio.run(main())
