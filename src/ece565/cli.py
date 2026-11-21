"""Reproducible single runs, known-answer demo, and a multi-seed pilot sweep."""
import argparse
import csv
import hashlib
import json
import platform
from pathlib import Path
from statistics import fmean
from .simulator import POLICIES, simulate
from .workloads import KINDS, generate, load, save


def write_json(path, value):
    Path(path).write_text(json.dumps(value,indent=2)+'\n')


def export(result, directory):
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    write_json(directory/'run.json',result.to_dict())
    for name,rows in [('tasks',result.tasks),('events',result.events),('segments',result.segments)]:
        with (directory/f'{name}.csv').open('w',newline='') as f:
            fields=list(dict.fromkeys(k for row in rows for k in row))
            if fields:
                writer=csv.DictWriter(f,fields)
                writer.writeheader()
                writer.writerows(rows)


def demo(out, plots):
    from .simulator import Task
    out.mkdir(parents=True,exist_ok=True)
    tasks=[Task(f'P{i+1}',0,b) for i,b in enumerate([12,2,10,3])]
    save(tasks,out/'workload.json')
    results=[simulate(tasks,2,p,1,0) for p in POLICIES]
    for r in results:
        export(r,out/r.policy)
        print(f'{r.policy:18} makespan={r.metrics["makespan"]:3} '
              f'waiting={r.metrics["mean_waiting"]:5.2f} migrations={r.metrics["migrations"]}')
    if plots:
        from .plots import gantt,code_figure
        gantt(results,out/'gantt.png','Known-answer demonstration | bursts 12, 2, 10, 3 | penalty 1')
        code_figure(out/'source_excerpt.png')
        from .plots import architecture
        architecture(out/'architecture.png')
        four_tasks=[Task(f'P{i+1}',0,b) for i,b in enumerate([12,2,10,3,9,2,8,2])]
        four_results=[simulate(four_tasks,4,p,1,0) for p in POLICIES]
        save(four_tasks,out/'four_core_workload.json')
        for r in four_results:
            export(r,out/'four_core'/r.policy)
        gantt(four_results,out/'four_core_gantt.png',
              'Four-core progress demonstration | 8 tasks | penalty 1')


def experiment(out, plots):
    out.mkdir(parents=True,exist_ok=True)
    rows=[]
    seeds=(7,19,42)
    hashes={}
    for kind in KINDS:
        for seed in seeds:
            tasks=generate(kind,120,seed)
            file=out/'workloads'/f'{kind}_{seed}.json'
            save(tasks,file)
            hashes[str(file.relative_to(out))]=hashlib.sha256(file.read_bytes()).hexdigest()
            for cores in (4,8,16):
                for cost in (0,1,4,12):
                    for policy in POLICIES:
                        r=simulate(tasks,cores,policy,cost,2)
                        rows.append(dict(workload=kind,seed=seed,cores=cores,
                                         migration_cost=cost,margin=2,policy=policy,
                                         **{k:v for k,v in r.metrics.items() if not isinstance(v,list)}))
                        if kind=='heterogeneous' and seed==7 and cores==4 and cost==4:
                            export(r,out/'example_runs'/policy)
    with (out/'summary.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write_json(out/'manifest.json',dict(python=platform.python_version(),
               seeds=list(seeds),tasks_per_workload=120,cores=[4,8,16],
               penalties=[0,1,4,12],margin=2,policies=list(POLICIES),
               runs=len(rows),workload_sha256=hashes))
    lines=['# Scheduling experiment results','',
           'Reproduce: `PYTHONPATH=src python3 -m ece565 experiment --no-plots`','',
           f'{len(rows)} runs across three workload types, three seeds, 4/8/16 cores, '
           f'four penalties, and {len(POLICIES)} policies.',
           'Each workload has 120 tasks. All policies receive identical saved inputs.',
           'Changing the migration penalty only affects policies that can migrate tasks.',
           'Values below use 8 cores, migration penalty 4, margin 2; mean across seeds 7, 19, 42.','',
           '| Workload | Policy | Makespan | Mean waiting | 95th-percentile waiting | Utilization | Migrations |',
           '|---|---|---:|---:|---:|---:|---:|']
    for kind in KINDS:
        for policy in POLICIES:
            selected=[r for r in rows if r['workload']==kind and r['cores']==8
                      and r['migration_cost']==4 and r['policy']==policy]
            means=[fmean(r[k] for r in selected) for k in
                   ('makespan','mean_waiting','p95_waiting','mean_utilization','migrations')]
            lines.append(f'| {kind} | {policy} | {means[0]:.2f} | {means[1]:.2f} | '
                         f'{means[2]:.2f} | {means[3]:.1%} | {means[4]:.2f} |')
    lines+=['','These results come from synthetic workloads on identical simulated cores.',
           'The CSV contains every run.',
            'The 95th-percentile column averages the per-run nearest-rank percentiles across seeds.',
            'Shortest job first assumes burst lengths are known when dispatching tasks.']
    (out/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    if plots:
        from .plots import comparison
        comparison(rows,out/'comparison.png')
    print(f'Completed {len(rows)} runs. Results: {out}/summary.csv')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    for name in ('demo','experiment'):
        p=sub.add_parser(name)
        default_directory = 'expanded_experiment' if name == 'experiment' else name
        p.add_argument('--out',type=Path,default=Path('results')/default_directory)
        p.add_argument('--no-plots',action='store_true')
    p=sub.add_parser('run')
    p.add_argument('--input',type=Path)
    p.add_argument('--workload',choices=KINDS,default='heterogeneous')
    p.add_argument('--tasks',type=int,default=120)
    p.add_argument('--seed',type=int,default=7)
    p.add_argument('--cores',type=int,default=4)
    p.add_argument('--policy',choices=POLICIES,default='round_robin')
    p.add_argument('--migration-cost',type=int,default=1)
    p.add_argument('--margin',type=int,default=0)
    p.add_argument('--out',type=Path,default=Path('results/run'))
    p.add_argument('--no-plots',action='store_true')
    args=parser.parse_args()
    try:
        if args.command=='demo':
            demo(args.out,not args.no_plots)
        elif args.command=='experiment':
            experiment(args.out,not args.no_plots)
        else:
            tasks=load(args.input) if args.input else generate(args.workload,args.tasks,args.seed)
            r=simulate(tasks,args.cores,args.policy,args.migration_cost,args.margin)
            export(r,args.out)
            save(tasks,args.out/'workload.json')
            if not args.no_plots:
                from .plots import gantt
                gantt([r],args.out/'gantt.png')
            print(json.dumps(r.metrics,indent=2))
    except (ValueError,OSError) as exc:
        parser.error(str(exc))
    except ImportError as exc:
        parser.error(f'{exc}. Install plotting extras or use --no-plots.')
