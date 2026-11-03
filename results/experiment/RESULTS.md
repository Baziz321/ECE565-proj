# Pilot experiment results

Reproduce: `PYTHONPATH=src python3 -m ece565 experiment`

432 runs: three workload types, three seeds, 4/8/16 cores, four penalties, four policies.
Each workload has 120 tasks. All policies receive identical saved inputs.
Values below use 8 cores, migration penalty 4, margin 2; mean across seeds 7, 19, 42.

| Workload | Policy | Makespan | Waiting | Utilization | Migrations |
|---|---|---:|---:|---:|---:|
| balanced | round_robin | 155.33 | 64.99 | 96.1% | 0.00 |
| balanced | least_loaded | 154.67 | 64.94 | 96.5% | 0.00 |
| balanced | work_stealing | 157.67 | 65.04 | 94.7% | 2.67 |
| balanced | migration_aware | 156.67 | 65.58 | 95.3% | 3.67 |
| heterogeneous | round_robin | 311.33 | 95.08 | 68.5% | 0.00 |
| heterogeneous | least_loaded | 233.33 | 83.29 | 89.9% | 0.00 |
| heterogeneous | work_stealing | 241.67 | 87.95 | 86.7% | 13.33 |
| heterogeneous | migration_aware | 245.67 | 87.18 | 85.3% | 16.33 |
| bursty | round_robin | 248.67 | 17.47 | 79.7% | 0.00 |
| bursty | least_loaded | 219.33 | 13.69 | 90.1% | 0.00 |
| bursty | work_stealing | 222.33 | 17.25 | 88.8% | 23.33 |
| bursty | migration_aware | 226.67 | 16.88 | 87.2% | 18.00 |

These are synthetic pilot results, not measurements of a real CPU or evidence of universal superiority.
The full CSV contains every run; the figure shows sample standard deviation across seeds.
The migration-aware rule optimizes a predicted individual finish-time saving, not global makespan.
More seeds, wider penalty/margin sweeps, and workload sensitivity analysis remain for the final study.
