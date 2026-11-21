import unittest
from collections import Counter
from random import Random
from ece565 import POLICIES, Task, simulate
from ece565.simulator import migration_worthwhile
from ece565.workloads import generate


def jobs(bursts, arrival=0):
    return [Task(f"P{i+1}", arrival, b) for i, b in enumerate(bursts)]


class KnownAnswers(unittest.TestCase):
    def test_round_robin(self):
        r = simulate(jobs([8, 3, 5, 2]), 2)
        self.assertEqual([t['completion'] for t in r.tasks], [8, 3, 13, 5])
        self.assertEqual([t['core'] for t in r.tasks], [0, 1, 0, 1])
        self.assertEqual(r.metrics['makespan'], 13)
        self.assertEqual(r.metrics['mean_turnaround'], 7.25)
        self.assertEqual(r.metrics['mean_waiting'], 2.75)
        self.assertEqual(r.metrics['mean_response'], 2.75)
        self.assertAlmostEqual(r.metrics['mean_utilization'], 18/26)
        self.assertAlmostEqual(r.metrics['utilization_std'], 4/13)

    def test_least_loaded(self):
        r = simulate(jobs([12, 2, 10, 3]), 2, 'least_loaded')
        self.assertEqual([t['core'] for t in r.tasks], [0, 1, 1, 0])
        self.assertEqual([t['completion'] for t in r.tasks], [12, 2, 12, 15])
        self.assertEqual(r.metrics['makespan'], 15)
        self.assertEqual(simulate(jobs([12, 2, 10, 3]), 2).metrics['makespan'], 22)

    def test_steal_known_answer(self):
        r = simulate(jobs([12, 2, 10, 3]), 2, 'work_stealing', 1)
        self.assertEqual([t['completion'] for t in r.tasks], [12, 2, 16, 5])
        self.assertEqual(r.metrics['migrations'], 1)
        self.assertEqual(r.metrics['migration_time'], 1)
        self.assertEqual([s for s in r.segments if s['kind']=='migration'],
                         [dict(core=1, task='P3', kind='migration', start=5, end=6)])
        self.assertEqual(r.tasks[2]['start'], 6)

    def test_high_cost_steal_hurts(self):
        r = simulate(jobs([12, 2, 10, 3]), 2, 'work_stealing', 20)
        self.assertEqual(r.metrics['makespan'], 35)
        self.assertEqual(r.tasks[2]['start'], 25)

    def test_aware_rejects_cost_equal_to_saving(self):
        r = simulate(jobs([12, 2, 10, 3]), 2, 'migration_aware', 100)
        self.assertEqual(r.metrics['makespan'], 22)
        self.assertEqual(r.metrics['migrations'], 0)
        self.assertFalse(migration_worthwhile(20, 13, 7, 0))
        self.assertFalse(migration_worthwhile(20, 13, 5, 2))
        self.assertTrue(migration_worthwhile(20, 13, 5, 1))

    def test_aware_known_answer(self):
        r = simulate(jobs([12, 2, 10, 3]), 2, 'migration_aware', 1)
        self.assertEqual([t['completion'] for t in r.tasks], [12, 2, 16, 5])
        move = next(e for e in r.events if e['kind']=='migration')
        self.assertEqual((move['time'], move['task'], move['predicted_saving']), (0, 'P3', 7))
        # Transfer is at t=0; penalty starts only at destination queue head t=5.
        self.assertEqual(next(e['time'] for e in r.events if e['kind']=='migration_start'), 5)

    def test_zero_cost_migration(self):
        for policy in ('work_stealing', 'migration_aware'):
            r = simulate(jobs([12, 2, 10, 3]), 2, policy, 0)
            self.assertEqual(r.tasks[2]['start'], 5)
            self.assertEqual(r.metrics['makespan'], 15)
            self.assertFalse(any(s['kind']=='migration' for s in r.segments))

    def test_remaining_work_not_original_burst_or_queue_count(self):
        r = simulate([Task('a',0,10), Task('b',0,2), Task('c',9,3)],
                     2, 'least_loaded')
        self.assertEqual(r.tasks[2]['core'], 1)
        r = simulate([Task('a',0,10), Task('b',0,12), Task('c',9,3)],
                     2, 'least_loaded')
        self.assertEqual(r.tasks[2]['core'], 0)

    def test_simultaneous_completions_precede_arrivals(self):
        r = simulate([Task('a',0,2), Task('b',0,2), Task('c',2,1)],
                     2, 'least_loaded')
        self.assertEqual([e['kind'] for e in r.events if e['time']==2],
                         ['completion', 'completion', 'arrival', 'assignment', 'dispatch'])
        self.assertEqual(r.tasks[2]['core'], 0)
        self.assertEqual(r.tasks[2]['start'], 2)

    def test_same_time_fifo_and_stable_input_order(self):
        r = simulate([Task('z',0,2), Task('a',0,1), Task('b',2,1)], 1)
        self.assertEqual([t['start'] for t in r.tasks], [0,2,3])
        self.assertEqual([e['task'] for e in r.events if e['kind']=='dispatch'], ['z','a','b'])

    def test_arrival_during_migration_cannot_overtake(self):
        tasks = jobs([12,2,10,3]) + [Task('P5',6,30), Task('P6',7,1)]
        r = simulate(tasks, 2, 'work_stealing', 3)
        self.assertEqual(r.tasks[2]['start'], 8)
        self.assertEqual(r.tasks[5]['start'], 18)
        self.assertEqual([e['kind'] for e in r.events if e['time']==8],
                         ['migration_end', 'dispatch'])

    def test_migration_end_before_same_time_arrival(self):
        r = simulate(jobs([12,2,10,3])+[Task('late',6,1)], 2, 'work_stealing', 1)
        self.assertEqual([e['kind'] for e in r.events if e['time']==6],
                         ['migration_end','dispatch','arrival','assignment'])

    def test_all_three_event_types_at_same_timestamp(self):
        r = simulate(jobs([12,2,10,3])+[Task('late',12,1)], 2, 'work_stealing', 7)
        self.assertEqual([e['kind'] for e in r.events if e['time']==12],
                         ['completion','migration_end','dispatch','arrival','assignment','dispatch'])
        self.assertEqual(r.tasks[2]['start'], 12)

    def test_nonzero_origin_and_idle_gap(self):
        r = simulate([Task('a',10,2), Task('b',20,3)], 1)
        self.assertEqual(r.metrics['makespan'], 13)
        self.assertAlmostEqual(r.metrics['mean_utilization'], 5/13)
        self.assertEqual(r.metrics['mean_waiting'], 0)

    def test_empty(self):
        for policy in POLICIES:
            r = simulate([], 4, policy)
            self.assertEqual(r.metrics['makespan'], 0)
            self.assertEqual(r.metrics['mean_utilization'], 0)

    def test_one_core_cannot_migrate(self):
        for policy in POLICIES:
            r = simulate(jobs([4,2,3]), 1, policy)
            expected = [9,2,5] if policy == 'shortest_job_first' else [4,6,9]
            self.assertEqual([t['completion'] for t in r.tasks], expected)
            self.assertEqual(r.metrics['migrations'], 0)

    def test_shortest_queue_counts_running_tasks(self):
        tasks = [Task('a',0,10), Task('b',0,2), Task('c',0,3), Task('d',2,1)]
        r = simulate(tasks, 2, 'shortest_queue')
        self.assertEqual([t['core'] for t in r.tasks], [0,1,0,1])
        self.assertEqual([t['completion'] for t in r.tasks], [10,2,13,3])

    def test_shortest_job_first_preserves_ties_and_does_not_preempt(self):
        tasks = [Task('a',0,10), Task('b',1,5), Task('c',1,2), Task('d',2,2)]
        r = simulate(tasks, 1, 'shortest_job_first')
        self.assertEqual([t['start'] for t in r.tasks], [0,14,10,12])
        self.assertEqual(r.metrics['p95_waiting'], 13)

    def test_invalid_input(self):
        for kw in ({'cores':0}, {'cores':True}, {'migration_cost':-1},
                   {'margin':0.5}, {'policy':'unknown'}):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                simulate(jobs([1]), **kw)
        for ts in ([Task('a',-1,2)], [Task('a',0,0)], [Task('a',0,1.5)],
                   [Task('a',0,2), Task('a',1,2)], [Task('',0,1)]):
            with self.subTest(tasks=ts), self.assertRaises(ValueError):
                simulate(ts)


class Invariants(unittest.TestCase):
    def check_result(self, tasks, r):
        runs = [s for s in r.segments if s['kind']=='run']
        self.assertEqual(Counter(s['task'] for s in runs), Counter(t.id for t in tasks))
        self.assertEqual(sum(s['end']-s['start'] for s in runs), sum(t.burst for t in tasks))
        self.assertEqual(len([e for e in r.events if e['kind']=='completion']), len(tasks))
        for core in range(r.cores):
            ss = sorted((s for s in r.segments if s['core']==core), key=lambda s:s['start'])
            self.assertTrue(all(a['end']<=b['start'] for a,b in zip(ss,ss[1:])))
        for t in r.tasks:
            self.assertGreaterEqual(t['start'], t['arrival'])
            self.assertEqual(t['completion']-t['start'], t['burst'])
            self.assertEqual(t['waiting'], t['response'])
            self.assertLessEqual(t['migrations'], 1)
            self.assertGreaterEqual(t['waiting'], t['migrations']*r.migration_cost)
        for e in r.events:
            if e['kind']=='migration':
                row = next(t for t in r.tasks if t['id']==e['task'])
                self.assertLessEqual(e['time'], row['start'])
                self.assertNotEqual(e['source'], e['core'])
                if r.policy=='migration_aware':
                    self.assertGreater(e['predicted_saving'], r.migration_cost+r.margin)
        charged = sum(s['end']-s['start'] for s in r.segments if s['kind']=='migration')
        self.assertEqual(charged, r.metrics['migration_time'])
        self.assertTrue(all(0<=u<=1 for u in r.metrics['utilization']))

    def test_workload_matrix(self):
        for seed in (0,7,19):
            for kind in ('balanced','heterogeneous','bursty'):
                tasks = generate(kind,120,seed)
                for cores in (4,8,16):
                    for cost in (0,3,20):
                        for policy in POLICIES:
                            with self.subTest(seed=seed, kind=kind, cores=cores,
                                              cost=cost, policy=policy):
                                self.check_result(tasks, simulate(tasks,cores,policy,cost,2))

    def test_baselines_against_independent_availability_oracle(self):
        # An independent recurrence needs no event heap for non-migrating FIFO policies.
        rng = Random(17)
        for _ in range(40):
            tasks = [Task(str(i),rng.randrange(20),rng.randrange(1,20)) for i in range(30)]
            for policy in ('round_robin','least_loaded'):
                free = [0]*4
                expected = {}
                for ordinal, (_, t) in enumerate(sorted(enumerate(tasks),key=lambda x:(x[1].arrival,x[0]))):
                    core = ordinal%4 if policy=='round_robin' else min(
                        range(4),key=lambda c:(max(free[c],t.arrival),c))
                    start = max(free[core],t.arrival)
                    free[core] = start+t.burst
                    expected[t.id] = (core,start,free[core])
                r = simulate(tasks,4,policy)
                self.assertEqual({t['id']:(t['core'],t['start'],t['completion']) for t in r.tasks},expected)

    def test_replay_and_no_input_mutation(self):
        tasks = generate('bursty',80,9)
        for policy in POLICIES:
            self.assertEqual(simulate(tasks,4,policy).to_dict(),simulate(tasks,4,policy).to_dict())
        self.assertEqual(tasks,generate('bursty',80,9))

    def test_time_translation(self):
        tasks = generate('heterogeneous',40,42)
        shifted = [Task(t.id,t.arrival+100,t.burst) for t in tasks]
        for policy in POLICIES:
            a,b = simulate(tasks,4,policy,3),simulate(shifted,4,policy,3)
            self.assertEqual(a.metrics,b.metrics)
            self.assertEqual([t['start']+100 for t in a.tasks],[t['start'] for t in b.tasks])


if __name__=='__main__':
    unittest.main()
