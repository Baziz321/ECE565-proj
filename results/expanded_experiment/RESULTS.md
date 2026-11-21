# Scheduling experiment results

Reproduce: `PYTHONPATH=src python3 -m ece565 experiment --no-plots`

648 runs across three workload types, three seeds, 4/8/16 cores, four penalties, and 6 policies.
Each workload has 120 tasks. All policies receive identical saved inputs.
Changing the migration penalty only affects policies that can migrate tasks.
Values below use 8 cores, migration penalty 4, margin 2; mean across seeds 7, 19, 42.

| Workload | Policy | Makespan | Mean waiting | 95th-percentile waiting | Utilization | Migrations |
|---|---|---:|---:|---:|---:|---:|
| balanced | round_robin | 155.33 | 64.99 | 127.00 | 96.1% | 0.00 |
| balanced | least_loaded | 154.67 | 64.94 | 127.67 | 96.5% | 0.00 |
| balanced | work_stealing | 157.67 | 65.04 | 127.00 | 94.7% | 2.67 |
| balanced | migration_aware | 156.67 | 65.58 | 128.00 | 95.3% | 3.67 |
| balanced | shortest_queue | 161.00 | 65.13 | 128.33 | 92.7% | 0.00 |
| balanced | shortest_job_first | 154.67 | 60.03 | 128.33 | 96.5% | 0.00 |
| heterogeneous | round_robin | 311.33 | 95.08 | 223.67 | 68.5% | 0.00 |
| heterogeneous | least_loaded | 233.33 | 83.29 | 171.33 | 89.9% | 0.00 |
| heterogeneous | work_stealing | 241.67 | 87.95 | 185.33 | 86.7% | 13.33 |
| heterogeneous | migration_aware | 245.67 | 87.18 | 185.00 | 85.3% | 16.33 |
| heterogeneous | shortest_queue | 333.33 | 93.46 | 212.00 | 64.7% | 0.00 |
| heterogeneous | shortest_job_first | 233.33 | 43.11 | 137.33 | 89.9% | 0.00 |
| bursty | round_robin | 248.67 | 17.47 | 45.33 | 79.7% | 0.00 |
| bursty | least_loaded | 219.33 | 13.69 | 32.33 | 90.1% | 0.00 |
| bursty | work_stealing | 222.33 | 17.25 | 39.00 | 88.8% | 23.33 |
| bursty | migration_aware | 226.67 | 16.88 | 36.67 | 87.2% | 18.00 |
| bursty | shortest_queue | 244.67 | 18.09 | 46.00 | 80.8% | 0.00 |
| bursty | shortest_job_first | 219.33 | 11.66 | 28.33 | 90.1% | 0.00 |

These results come from synthetic workloads on identical simulated cores.
The CSV contains every run.
The 95th-percentile column averages the per-run nearest-rank percentiles across seeds.
Shortest job first assumes burst lengths are known when dispatching tasks.
