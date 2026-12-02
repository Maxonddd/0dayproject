# Scale: from one demo city to a real city

The mentors asked how the data solution holds up at city scale, and to think
about the city at the macro level. This is how SentinelFlow scales, and what
was measured.

## Measured (scripts/scale_benchmark.py)

The detection pipeline (`backend/city/city_log_pipeline.py`) parses raw syslog
lines and runs the detection rules. Measured in-process on a 4-core cloud VM:

| Setup | Lines | Throughput |
|---|---|---|
| 1 pipeline | 200,000 | ~109,000 lines/s (~9.4 billion lines/day) |
| 4 pipelines in parallel (one per district) | 1,000,000 | ~322,000 lines/s (~27.8 billion lines/day) |

Both runs found the brute-force attack hidden among the normal lines.
Run it yourself:

    python scripts/scale_benchmark.py
    python scripts/scale_benchmark.py --lines 1000000 --workers 4

For scale: a city of 250,000 residents with ~50,000 connected devices that
each log once every 10 seconds produces ~5,000 lines/s. One pipeline handles
about 20 times that.

## How it scales out

```
 devices / sensors / servers         per district                   city SOC
 ----------------------------        ----------------------         ---------------------------
 cameras, traffic, water,     --->   message queue (Kafka)   --->   incidents only:
 power, IoT, IT (syslog)             partitioned by district        correlation across districts,
                                     log pipeline x N               false-alarm gate, recovery plan,
                                     (stateless per partition)      field tasks, macro view
```

* **Partition by district.** Detection rules look at one device or one
  network segment at a time, so each district's stream is processed by its
  own pipeline with no shared state. Adding districts adds pipelines.
* **Only incidents travel up.** 1,000,000 log lines become a handful of
  events (the benchmark: 1 detection in 200,000 lines). The SOC engine
  correlates events, not raw lines, so it stays small.
* **Cross-district correlation happens once, centrally.** An attack that
  moves from the West district substation to the Central server is caught by
  the correlation engine, which sees the events from every district.
* **Macro view.** `GET /integration/city-overview` rolls every system up by
  district and by service (energy, water, transport, public safety...),
  estimates how many residents are affected, and shows the pipeline's volume
  and throughput. The dashboard shows it under Overview > City-wide view.

## What a production deployment would add

* Kafka (or similar) in front of the pipelines, so a burst is buffered, not lost.
* A time-series store for raw logs (retention, forensics); only events go to the SOC database.
* Asset inventory loaded from the city's CMDB through the `SENTINEL_ASSET_SOURCE` plug-in
  (see INTEGRATION.md) instead of the 9 demo systems.
