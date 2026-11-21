# ECE565 multicore load-balancing simulator

A Python discrete-event simulator comparing **round robin, least-loaded allocation, work stealing, migration-aware scheduling, shortest queue, and shortest job first**. Tasks run to completion on identical simulated cores. Migration is limited to waiting tasks.

## Run locally

Python 3.10+ is sufficient for the engine, workloads, CSV/JSON exports, and tests. Matplotlib is needed only for images.

```sh
# From this repository; no installation required:
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 -m ece565 demo
PYTHONPATH=src python3 -m ece565 experiment

# A custom run:
PYTHONPATH=src python3 -m ece565 run --cores 8 --policy migration_aware \
  --workload heterogeneous --tasks 120 --seed 7 --migration-cost 4 --margin 2

# Explicit workload, with no plotting dependency:
PYTHONPATH=src python3 -m ece565 run --input workloads/known_answer.json \
  --cores 2 --policy round_robin --no-plots
```

If Matplotlib is missing, use `--no-plots` or install in a virtual environment:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[plots]'
ece565 demo
```

Commands overwrite their output directory's generated files. Use `--out results/my_run` to retain a separate run.

## Results already included

- [Four-core demonstration](results/demo/four_core_gantt.png): all four policies on eight tasks.
- [Known-answer Gantt chart](results/demo/gantt.png): hand-checkable two-core case.
- [Architecture](results/demo/architecture.png) and [source excerpt](results/demo/source_excerpt.png), rendered from actual implementation.
- [Pilot results](results/experiment/RESULTS.md), [full CSV](results/experiment/summary.csv), and [comparison figure](results/experiment/comparison.png).
- [Six-policy experiment](results/expanded_experiment/RESULTS.md), [full CSV](results/expanded_experiment/summary.csv), and [run manifest](results/expanded_experiment/manifest.json).
- [Progress report notes for November 5](docs/PROGRESS_REPORT.md).
- [Validation output](results/validation.txt).

`demo` regenerates both small examples, execution traces, and figures. `experiment` writes 648 runs to `results/expanded_experiment/` by default, covering 3 workload types, 3 seeds, 3 core counts, 4 penalties, and 6 policies. Inputs are saved once per workload and seed and reused for every policy. The manifest records parameters, Python version, and SHA-256 hashes of the inputs. The expanded results include detailed traces for a representative 4-core experiment. Use `experiment --no-plots` to reproduce the included data without Matplotlib.

On the heterogeneous workload with 8 cores and migration penalty 4, shortest job first reduced mean waiting from 83.29 to 43.11 time units compared with least loaded, with both averaging a 233.33-unit makespan. Shortest queue averaged a 333.33-unit makespan on that workload. On the balanced workload, shortest job first lowered mean waiting from 64.94 to 60.03 while the 95th-percentile wait rose from 127.67 to 128.33. These comparisons average the three workload seeds.

## Model and precise scheduling rules

Time is expressed in arbitrary **integer units**. Arrival times, penalties, and safety margins must be nonnegative integers; burst lengths must be positive integers. IDs are unique nonempty strings. Equal-time arrivals preserve input order. All other ties favor the lowest core ID; migration-aware candidate ties favor source core, FIFO position, then destination core. No randomness occurs inside the engine.

At each timestamp, the heap supplies a batch of events:

1. Complete all CPU bursts and free their cores.
2. End migration delays and start the reserved tasks.
3. Admit arrivals and append them to assigned queues in stable input order.
4. Invoke the balancing policy using the updated state.
5. Dispatch each idle core's next task according to the policy and schedule its completion or migration-delay end.

A migration-end event dispatches its already reserved task before new arrivals. Normal dispatch occurs after balancing. Thus all tasks admitted in a batch are eligible waiting candidates before normal dispatch. Migration-aware makes **at most one move per timestamp batch containing an arrival or completion**; it does not rebalance on migration-end-only batches. Stealing checks idle cores at every batch in ascending core order, so multiple idle cores can steal sequentially with updated state.

| Policy | Arrival placement | Rebalancing |
|---|---|---|
| Round robin | Cyclic core ID | None |
| Least loaded | Minimum remaining CPU work; tie by core ID | None |
| Work stealing | Round robin | Empty idle core takes the last eligible waiting task from the queue with largest queued work |
| Migration aware | Round robin | Consider every eligible waiting task and destination; move the candidate with largest qualifying predicted saving |
| Shortest queue | Fewest jobs assigned to the core, counting its running job and waiting jobs | None |
| Shortest job first | Minimum remaining CPU work, as in least loaded | None |

Shortest job first selects the shortest waiting burst on each idle core. Equal-length bursts retain queue order. All other policies dispatch in FIFO order. Shortest job first uses known burst lengths and never interrupts a running task.

Work stealing measures donor backlog by queued bursts plus any pending penalties; it excludes the donor's running task. It skips already-migrated tasks when choosing a tail candidate. Each task can migrate at most once under either moving policy. Source removal preserves the remaining FIFO order, and destination insertion is always at the tail.

### Migration accounting

The transfer itself is instantaneous. A moved task carries a pending penalty `m`. **When it reaches the destination queue head, the destination core is reserved for `m` time units, followed immediately by its full CPU burst.** New arrivals cannot overtake it or execute during the reserved interval. Penalties do not overlap CPU execution on that core. They may overlap useful work on other cores, so total charged migration time is not necessarily the increase in makespan. A zero-cost migration starts without adding an event or a zero-length interval.

The migration-aware rule is:

`predicted_source_finish - predicted_destination_finish_without_new_cost > m + margin`

FIFO finish predictions include the running task's remaining work, all work ahead of the candidate, and already committed migration delays. The destination estimate appends the candidate to the destination queue but excludes its **new** penalty; the threshold charges that penalty exactly once. Known burst lengths are an explicit idealized assumption. A local finish-time improvement does not guarantee a smaller global makespan or fewer migrations.

## Metrics

For task arrival `a`, burst `b`, start `S`, and completion `C`:

- Turnaround: `C - a`; waiting: `C - a - b`; response: `S - a`.
- Waiting equals response in this non-preemptive, one-burst model, including any migration delay.
- The 95th-percentile wait uses the nearest-rank method on each run's task waiting times.
- Makespan: `max(C) - min(a)`; internal idle gaps count, time before first arrival does not.
- Per-core utilization: useful burst time on that core divided by makespan. Migration intervals are excluded from useful time.
- Imbalance: population standard deviation of per-core utilization, expressed as a fraction.
- Migration count and charged time: number of transfers and `count × m`.
- Throughput: completed tasks per makespan unit. Empty workloads return zero metrics.

All task timings, metrics, migration predictions, and ordered events are available in each run's JSON; tasks, segments, and events also have CSV exports. Core indices start at zero.

## Workloads and validation

Generators use a private `random.Random(seed)` and integer draws. `balanced` has bursts 8–12 and twelve arrivals per time unit. `heterogeneous` has a 25% chance of burst 30–60, otherwise 1–6, with the same arrivals. `bursty` releases groups of 24 every 40 units with jitter 0–3 and bursts 2–25. These are controlled synthetic workloads, not calibrated CPU traces. Saved JSON inputs are the canonical replay artifacts across Python versions.

Tests cover exact completion times, strict migration threshold boundaries, simultaneous events, stable FIFO order, migration reservation, zero/high penalties, nonzero time origins, idle gaps, invalid inputs, replay, and independent baseline calculations. A 486-configuration matrix checks task conservation, one execution per task, no overlapping core intervals, service-time conservation, migration accounting, and utilization bounds.

## Code map

- `src/ece565/simulator.py`: task/core state, priority queue, policies, predictions, metrics.
- `src/ece565/workloads.py`: seeded generators and JSON workloads.
- `src/ece565/cli.py`: demonstrations, exports, experiment sweep.
- `src/ece565/plots.py`: headless report figures.
- `tests/test_simulator.py`: known answers, independent oracle, invariant checks.

The engine uses a timestamp heap rather than a time-step loop. Migration-aware candidate search is intentionally exhaustive for clarity at this scale; no scheduler computation cost is charged. Future work includes larger seed sets, margin sensitivity, starvation/fairness analysis, and profiling candidate search. Cache coherence, NUMA effects, I/O blocking, preemption, and real kernel behavior remain outside the model. Results should not be presented as real CPU speedups.
