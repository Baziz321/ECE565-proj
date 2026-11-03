# ECE565 progress report materials — November 5 milestone

## Implementation status

The Python discrete-event simulator is runnable with 4, 8, and 16 simulated cores. Static round robin and least-loaded allocation are complete. Initial work-stealing and migration-aware policies are also implemented and tested, ahead of the baseline milestone. Each core executes one non-preemptive task at a time from its own FIFO queue. Running tasks cannot migrate, and a waiting task can move at most once.

A priority queue advances directly between arrivals, completions, and migration-delay ends. Equal-time events are batched in a documented order. The program exports task timings, ordered events, execution intervals, and performance metrics as JSON and CSV. Matplotlib generates per-core execution timelines and policy comparisons.

## Evidence to include

1. `results/demo/architecture.png`: implementation architecture.
2. `results/demo/four_core_gantt.png`: four-core scheduling example across all policies.
3. `results/demo/source_excerpt.png`: exact source rendering of FIFO prediction and migration threshold; labeled as a rendered excerpt, not a captured application screenshot.
4. `results/demo/gantt.png`: small known-answer validation figure.
5. `results/experiment/comparison.png`: multi-seed pilot comparison with sample-standard-deviation error bars.
6. `results/validation.txt`: actual test-run transcript; full numeric results are in `results/experiment/summary.csv`.

## Deterministic validation

For two cores and tasks P1–P4 arriving at zero with bursts 8, 3, 5, 2, round robin completes them at 8, 3, 13, 5. Makespan is 13; average turnaround is 7.25 and average waiting is 2.75.

A second input has bursts 12, 2, 10, 3:

| Policy | Migration penalty | Makespan | Transfers |
|---|---:|---:|---:|
| Round robin | 1 | 22 | 0 |
| Least loaded | 1 | 15 | 0 |
| Work stealing | 1 | 16 | 1 |
| Migration aware | 1 | 16 | 1 |
| Work stealing | 20 | 35 | 1 |
| Migration aware | 20 | 22 | 0 |

For work stealing with penalty 1, core 1 becomes idle at time 5, steals P3, incurs delay from 5 to 6, and executes P3 from 6 to 16. For migration-aware scheduling, the same task moves at time 0 to the destination queue tail; it reaches the head at 5 and incurs the same 5–6 delay. Transfer time and delay-start time are distinct.

The tests also compare both non-migrating policies against an independent core-availability recurrence on randomized arrivals. Invariant checks span 972 configurations of workloads, seeds, core counts, penalties, and policies. They check exactly one execution per task, no overlapping run/delay intervals on a core, conservation of useful service time, at most one migration, nonnegative waiting, and exact penalty accounting. See the saved transcript for the current test count and outcome.

## Pilot results and interpretation

A 432-run pilot uses 120 tasks per workload, three seeds, core counts 4/8/16, penalties 0/1/4/12, and all four policies. At 8 cores and penalty 4, the heterogeneous workload's mean makespans are 311.33 for round robin, 233.33 for least loaded, 241.67 for stealing, and 245.67 for migration aware. The corresponding balanced workload gives 155.33, 154.67, 157.67, and 156.67.

These observations show that stronger initial placement is competitive when burst lengths are known. The current migration-aware heuristic does not outperform the other dynamic policy on every input and does not consistently reduce migration count. Its decision rule evaluates individual predicted finish-time savings; it does not directly optimize whole-workload makespan. The final evaluation should investigate these differences rather than assume the proposed policy is superior. Three seeds provide preliminary variation estimates, not a conclusive statistical study.

## Technical issues resolved

- Simultaneous completions must free all affected cores before arrivals are placed; stable batching makes this reproducible.
- Migration overhead must reserve the destination core. Merely adding cost to a completion timestamp could allow an arriving task to execute inside that interval; explicit migration-end events prevent this.
- Pending migration penalties must enter queue predictions while the candidate's new penalty is charged exactly once by the threshold.
- Waiting and response are identical under this non-preemptive one-burst model; both are retained to make that assumption visible.

## Next steps

Increase the seed count and sweep safety margins; examine cases in which individual finish-time improvements worsen global makespan. Profile exhaustive candidate search and consider a comparison policy that targets the critical core. Have teammates review policy semantics and independently reproduce the examples. Verify the selected research paper and prepare its required upload separately; the earlier conversation's bibliographic claims have not been independently verified in this implementation task.

## Scope and milestone note

These results describe an abstract simulator, not a Linux scheduler or actual CPU measurements. The progress milestone is November 5 as clarified by the user and stated in the attached proposal; earlier chat text mentioning November 7 is superseded. This document provides technical progress material, not a claim that a report or selected paper has been submitted.
