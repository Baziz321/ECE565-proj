"""Headless report figures; plotting is an optional dependency."""
import os
from pathlib import Path
import tempfile


def pyplot():
    os.environ.setdefault('MPLCONFIGDIR', str(Path(tempfile.gettempdir())/'ece565-mpl'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Sans', 'font.size':10,
                         'axes.spines.top':False, 'axes.spines.right':False})
    return plt


LABELS = {'round_robin':'Round robin', 'least_loaded':'Least loaded',
          'work_stealing':'Work stealing', 'migration_aware':'Migration aware',
          'shortest_queue':'Shortest queue', 'shortest_job_first':'Shortest job first'}
COLORS = ['#315a86','#168276','#df9537','#a75571','#6e64a4','#587342']


def gantt(results, path, title='Task execution and migration delay'):
    plt = pyplot()
    fig, axes = plt.subplots(len(results),1,figsize=(12,2.4*len(results)),squeeze=False)
    end = max((s['end'] for r in results for s in r.segments),default=1)
    for ax, r in zip(axes[:,0],results):
        for s in r.segments:
            migration = s['kind']=='migration'
            ax.barh(s['core'],s['end']-s['start'],left=s['start'],height=.6,
                    color='#ededed' if migration else COLORS[s['core']%len(COLORS)],
                    edgecolor='#666666' if migration else 'white',
                    hatch='///' if migration else None)
            if not migration and s['end']-s['start'] >= end/32:
                ax.text((s['start']+s['end'])/2,s['core'],s['task'],
                        va='center',ha='center',color='white',fontsize=8)
        ax.set_yticks(range(r.cores),[f'Core {i}' for i in range(r.cores)])
        ax.invert_yaxis()
        ax.set_xlim(0,end*1.02)
        ax.set_title(f"{LABELS[r.policy]} | makespan {r.metrics['makespan']} | "
                     f"migrations {r.metrics['migrations']}",loc='left',fontsize=11)
        ax.grid(axis='x',alpha=.15)
        ax.set_axisbelow(True)
    axes[-1,0].set_xlabel('Simulated time units (hatched region = destination migration delay)')
    fig.suptitle(title,fontsize=15,fontweight='bold')
    fig.tight_layout(rect=(0,0,1,.96))
    fig.savefig(path,dpi=180)
    plt.close(fig)


def comparison(rows,path):
    from statistics import fmean, stdev
    from .simulator import POLICIES
    plt = pyplot()
    fig,axes=plt.subplots(2,3,figsize=(15,8),sharex='col')
    kinds=('balanced','heterogeneous','bursty')
    for column, kind in enumerate(kinds):
        axes[0, column].set_title(kind.capitalize())
        for row, (metric, label) in enumerate(
                [('makespan', 'Makespan'), ('mean_waiting', 'Mean waiting')]):
            ax = axes[row, column]
            for i, policy in enumerate(POLICIES):
                vals = [r[metric] for r in rows if r['workload'] == kind and
                        r['cores'] == 8 and r['migration_cost'] == 4 and r['policy'] == policy]
                ax.bar(i, fmean(vals), yerr=stdev(vals) if len(vals) > 1 else 0,
                       color=COLORS[i], capsize=4)
            ax.set_ylabel(f'{label} (time units)')
            ax.grid(axis='y', alpha=.15)
            ax.set_axisbelow(True)
        axes[-1, column].set_xticks(range(len(POLICIES)), [LABELS[p] for p in POLICIES],
                                   rotation=30, ha='right')
    fig.suptitle('Scheduling comparison | 8 cores | migration cost 4 | margin 2\n'
                 '120 tasks per seed; bars = mean, whiskers = sample SD across 3 seeds',fontsize=13)
    fig.tight_layout(rect=(0,0,1,.88))
    fig.savefig(path,dpi=180)
    plt.close(fig)


def code_figure(path):
    """Render an exact source excerpt, explicitly labeled as such (not a UI capture)."""
    plt=pyplot()
    source=Path(__file__).with_name('simulator.py').read_text().splitlines()
    start=next(i for i,s in enumerate(source) if s.startswith('def finish_time'))
    stop=next(i for i,s in enumerate(source) if s.startswith('def simulate'))
    excerpt='\n'.join(f'{i+1:3}  {source[i]}' for i in range(start,stop))
    fig=plt.figure(figsize=(13,7),facecolor='#102333')
    fig.text(.04,.94,'ECE565 | FIFO prediction and migration threshold',
             color='white',fontsize=17,weight='bold')
    fig.text(.04,.88,'Rendered source excerpt from src/ece565/simulator.py',color='#9ec7df',fontsize=11)
    fig.text(.04,.80,excerpt,va='top',family='monospace',fontsize=11,color='#e4eef5',linespacing=1.5)
    fig.savefig(path,dpi=180,facecolor=fig.get_facecolor())
    plt.close(fig)


def architecture(path):
    plt=pyplot()
    from matplotlib.patches import FancyBboxPatch
    fig,ax=plt.subplots(figsize=(12,5))
    ax.set_xlim(0,12)
    ax.set_ylim(0,5)
    ax.axis('off')
    boxes=[(.3,2.8,2.5,1.1,'Seeded workloads\nID, arrival, burst'),
           (3.6,2.8,3,1.1,'Event engine\nClock + priority queue'),
           (7.5,2.8,4,1.1,'Core model\nWaiting queue + execution state'),
           (3.6,.5,3,1.1,'Scheduling policy\nPlacement + migration rule'),
           (7.5,.5,4,1.1,'Event log and metrics\nCSV / JSON / Gantt charts')]
    for x,y,w,h,label in boxes:
        ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0.06',
                                   facecolor='#edf4f8',edgecolor='#315a86',linewidth=1.5))
        ax.text(x+w/2,y+h/2,label,ha='center',va='center',fontsize=11)
    for start,end in [((2.85,3.35),(3.5,3.35)),((6.65,3.35),(7.4,3.35)),
                      ((5.1,2.7),(5.1,1.7)),((9.5,2.7),(9.5,1.7))]:
        ax.annotate('',xy=end,xytext=start,arrowprops=dict(arrowstyle='<->' if start[0]==5.1 else '->',
                                                        color='#315a86',lw=1.8))
    ax.text(.3,4.55,'ECE565 | Multicore load-balancing simulator',fontsize=18,weight='bold')
    ax.text(.3,.15,'Single simulated clock; identical cores; non-preemptive tasks; waiting-task-only migration.',fontsize=10)
    fig.tight_layout()
    fig.savefig(path,dpi=180)
    plt.close(fig)
