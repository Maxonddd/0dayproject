"""
Scale benchmark: how much log data can the detection pipeline take?

    python scripts/scale_benchmark.py                   # 200,000 lines, 1 process
    python scripts/scale_benchmark.py --lines 1000000 --workers 4

Feeds realistic syslog lines (mostly normal city traffic, with a brute-force
attack hidden in the middle) through backend/city/city_log_pipeline.py in
process, no HTTP, and prints lines per second. With --workers N it runs N
independent pipelines in parallel, one per district (how a real city would
shard the stream), and prints the combined throughput.

Nothing is sent to a running backend; no keys needed.
"""

import argparse
import os
import random
import sys
import time
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("JWT_SECRET_KEY", "benchmark-only")


NORMAL = [
    '<190>Dec  2 10:{m:02d}:{s:02d} muni-core-01 nginx: 10.20.{a}.{b} - - [02/Dec/2026:10:{m:02d}:{s:02d} +0000] "GET /api/permits HTTP/1.1" 200 512 "-" "Mozilla/5.0"',
    '<190>Dec  2 10:{m:02d}:{s:02d} muni-core-01 nginx: 10.20.{a}.{b} - - [02/Dec/2026:10:{m:02d}:{s:02d} +0000] "GET /static/app.js HTTP/1.1" 200 20480 "-" "Mozilla/5.0"',
    '<134>Dec  2 10:{m:02d}:{s:02d} trf-center-01 atms: junction=JCT-{b} plan=AM_PEAK cycle=90 status=OK',
    '<134>Dec  2 10:{m:02d}:{s:02d} env-sensor-07 sensord: pm25={a} temp=21.{b} battery=88 status=OK',
    '<134>Dec  2 10:{m:02d}:{s:02d} scada-wtr-01 hmi: tag=CL2_PPM value=1.{b} unit=mg/l status=OK',
]


def make_lines(n, seed=1):
    rnd = random.Random(seed)
    lines = []
    attack_at = n // 2
    for i in range(n):
        m, s = (i // 60) % 60, i % 60
        if attack_at <= i < attack_at + 10:
            lines.append(f'<190>Dec  2 10:{m:02d}:{s:02d} muni-core-01 nginx: 203.0.113.45 - - '
                         f'[02/Dec/2026:10:{m:02d}:{s:02d} +0000] "POST /login HTTP/1.1" 401 19 "-" "python-requests/2.32"')
            continue
        lines.append(rnd.choice(NORMAL).format(m=m, s=s, a=rnd.randint(1, 250), b=rnd.randint(1, 250)))
    return lines


def run_pipeline(args):
    lines, batch = args
    from backend.city.city_engine import EnhancedCityEngine
    from backend.city.city_log_pipeline import CityLogPipeline
    pipeline = CityLogPipeline(EnhancedCityEngine())
    started = time.perf_counter()
    detections = 0
    for i in range(0, len(lines), batch):
        detections += len(pipeline.ingest(lines[i:i + batch])["detections"])
    return len(lines), time.perf_counter() - started, detections


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lines", type=int, default=200_000)
    parser.add_argument("--workers", type=int, default=1, help="parallel pipelines (one per district)")
    parser.add_argument("--batch", type=int, default=1000, help="lines per batch (like POST /city/simulation/logs)")
    args = parser.parse_args()

    per_worker = args.lines // args.workers
    print(f"Generating {per_worker * args.workers:,} log lines...")
    chunks = [(make_lines(per_worker, seed=w), args.batch) for w in range(args.workers)]

    print(f"Running {args.workers} pipeline(s), batches of {args.batch}...")
    wall = time.perf_counter()
    if args.workers == 1:
        results = [run_pipeline(chunks[0])]
    else:
        with Pool(args.workers) as pool:
            results = pool.map(run_pipeline, chunks)
    wall = time.perf_counter() - wall

    total = sum(r[0] for r in results)
    detections = sum(r[2] for r in results)
    per_pipeline = [round(r[0] / r[1]) for r in results]
    print()
    print(f"  lines processed     {total:,}")
    print(f"  detections          {detections} (the hidden brute force, once per pipeline)")
    print(f"  per pipeline        {', '.join(f'{x:,}' for x in per_pipeline)} lines/s")
    print(f"  combined            {round(total / wall):,} lines/s ({round(total / wall * 86400 / 1e6):,} million lines/day)")


if __name__ == "__main__":
    main()
