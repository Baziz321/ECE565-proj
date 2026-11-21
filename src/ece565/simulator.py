"""Integer-time discrete-event engine; no host threads or time-step polling."""
from dataclasses import asdict, dataclass, field
import heapq
from itertools import count
from math import ceil
from statistics import fmean, pstdev

POLICIES = (
    "round_robin", "least_loaded", "work_stealing", "migration_aware",
    "shortest_queue", "shortest_job_first",
)


@dataclass(frozen=True)
class Task:
    id: str
    arrival: int
    burst: int


@dataclass
class _Job:
    task: Task
    core: int = -1
    start: int | None = None
    completion: int | None = None
    migrations: int = 0
    pending: int = 0


@dataclass
class _Core:
    queue: list = field(default_factory=list)
    active: _Job | None = None
    phase: str = "idle"
    until: int = 0


@dataclass
class Result:
    policy: str
    cores: int
    migration_cost: int
    margin: int
    tasks: list[dict]
    events: list[dict]
    segments: list[dict]
    metrics: dict

    def to_dict(self):
        return asdict(self)


def _integer(value, name, minimum):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")


def finish_time(core, now, through=None):
    """Absolute FIFO finish prediction, including already committed penalties."""
    end = max(now, core.until)
    if core.phase == "migration":
        end += core.active.task.burst
    for job in core.queue:
        end += job.pending + job.task.burst
        if job is through:
            break
    return end


def migration_worthwhile(source_finish, destination_finish, cost, margin):
    """Destination estimate excludes the candidate's new migration penalty."""
    return source_finish - destination_finish > cost + margin


def simulate(tasks, cores=4, policy="round_robin", migration_cost=1, margin=0):
    """Run fresh state. Equal-time arrivals preserve input order; ties use core ID.

    A timestamp is one atomic scheduling epoch: completions, migration ends,
    arrivals, rebalancing, then dispatch. Migration-aware makes at most one
    move per epoch containing an arrival/completion. Stealing checks idle cores
    in ascending order at every epoch. Each task can move at most once.
    """
    _integer(cores, "cores", 1)
    _integer(migration_cost, "migration_cost", 0)
    _integer(margin, "margin", 0)
    if policy not in POLICIES:
        raise ValueError(f"policy must be one of {POLICIES}")
    tasks = list(tasks)
    ids = set()
    for task in tasks:
        if not isinstance(task, Task) or not isinstance(task.id, str) or not task.id:
            raise ValueError("each task needs a nonempty string ID")
        if task.id in ids:
            raise ValueError(f"duplicate task ID: {task.id}")
        ids.add(task.id)
        _integer(task.arrival, "arrival", 0)
        _integer(task.burst, "burst", 1)
    jobs = [_Job(task) for task in tasks]
    cpus = [_Core() for _ in range(cores)]
    calendar, serial = [], count()
    events, segments = [], []

    def push(time, priority, kind, core, job):
        heapq.heappush(calendar, (time, priority, next(serial), kind, core, job))

    def log(kind, now, job, core, **extra):
        events.append(dict(time=now, kind=kind, task=job.task.id, core=core, **extra))

    def move(job, source, destination, now, **extra):
        cpus[source].queue.remove(job)
        cpus[destination].queue.append(job)
        job.core, job.migrations, job.pending = destination, 1, migration_cost
        log("migration", now, job, destination, source=source,
            cost=migration_cost, **extra)

    for job in jobs:
        push(job.task.arrival, 2, "arrival", -1, job)
    rr = 0
    while calendar:
        now = calendar[0][0]
        batch = []
        while calendar and calendar[0][0] == now:
            batch.append(heapq.heappop(calendar))
        rebalance_epoch = False
        for _, _, _, kind, core_id, job in batch:
            if kind == "completion":
                core = cpus[core_id]
                assert core.active is job and core.phase == "run"
                job.completion = now
                core.active, core.phase = None, "idle"
                log("completion", now, job, core_id)
                rebalance_epoch = True
            elif kind == "migration_end":
                core = cpus[core_id]
                assert core.active is job and core.phase == "migration"
                job.start = now
                core.phase, core.until = "run", now + job.task.burst
                segments.append(dict(core=core_id, task=job.task.id, kind="run",
                                     start=now, end=core.until))
                log("migration_end", now, job, core_id)
                log("dispatch", now, job, core_id)
                push(core.until, 0, "completion", core_id, job)
            else:
                log("arrival", now, job, -1)
                if policy in ("least_loaded", "shortest_job_first"):
                    destination = min(range(cores), key=lambda i: (finish_time(cpus[i], now), i))
                elif policy == "shortest_queue":
                    destination = min(range(cores), key=lambda i: (
                        len(cpus[i].queue) + (cpus[i].active is not None), i))
                else:
                    destination = rr % cores
                    rr += 1
                job.core = destination
                cpus[destination].queue.append(job)
                log("assignment", now, job, destination)
                rebalance_epoch = True

        if policy == "work_stealing":
            for destination, core in enumerate(cpus):
                if core.active is not None or core.queue:
                    continue
                # Backlog is queued service + pending penalties, not task count.
                sources = [i for i, c in enumerate(cpus) if i != destination
                           and any(j.migrations == 0 for j in c.queue)]
                if sources:
                    source = min(sources, key=lambda i: (
                        -sum(j.task.burst + j.pending for j in cpus[i].queue), i))
                    job = next(j for j in reversed(cpus[source].queue) if j.migrations == 0)
                    move(job, source, destination, now)
        elif policy == "migration_aware" and rebalance_epoch:
            best = None
            # Traversal order defines ties: source ID, FIFO position, destination ID.
            for source, core in enumerate(cpus):
                for job in core.queue:
                    if job.migrations:
                        continue
                    source_finish = finish_time(core, now, job)
                    for destination, other in enumerate(cpus):
                        if destination == source:
                            continue
                        destination_finish = finish_time(other, now) + job.task.burst
                        saving = source_finish - destination_finish
                        if migration_worthwhile(source_finish, destination_finish,
                                                migration_cost, margin):
                            if best is None or saving > best[0]:
                                best = (saving, job, source, destination,
                                        source_finish, destination_finish)
            if best:
                saving, job, source, destination, sf, df = best
                move(job, source, destination, now, predicted_saving=saving,
                     source_finish=sf, destination_finish_without_cost=df)

        for core_id, core in enumerate(cpus):
            if core.active is not None or not core.queue:
                continue
            position = 0
            if policy == "shortest_job_first":
                position = min(range(len(core.queue)), key=lambda i: core.queue[i].task.burst)
            job = core.queue.pop(position)
            core.active = job
            if job.pending:
                core.phase, core.until = "migration", now + job.pending
                segments.append(dict(core=core_id, task=job.task.id, kind="migration",
                                     start=now, end=core.until))
                log("migration_start", now, job, core_id)
                job.pending = 0
                push(core.until, 1, "migration_end", core_id, job)
            else:
                job.start = now
                core.phase, core.until = "run", now + job.task.burst
                segments.append(dict(core=core_id, task=job.task.id, kind="run",
                                     start=now, end=core.until))
                log("dispatch", now, job, core_id)
                push(core.until, 0, "completion", core_id, job)

    rows = []
    for job in jobs:
        assert job.start is not None and job.completion is not None
        rows.append(dict(id=job.task.id, arrival=job.task.arrival, burst=job.task.burst,
                         core=job.core, start=job.start, completion=job.completion,
                         migrations=job.migrations, response=job.start-job.task.arrival,
                         waiting=job.completion-job.task.arrival-job.task.burst,
                         turnaround=job.completion-job.task.arrival))
    makespan = max((r["completion"] for r in rows), default=0) - min(
        (t.arrival for t in tasks), default=0)
    busy = [sum(s["end"]-s["start"] for s in segments
                if s["core"] == i and s["kind"] == "run") for i in range(cores)]
    utilization = [b / makespan if makespan else 0.0 for b in busy]
    migrations = sum(r["migrations"] for r in rows)
    waits = sorted(r["waiting"] for r in rows)
    metrics = dict(tasks=len(rows), makespan=makespan,
                   mean_waiting=fmean(waits) if waits else 0.0,
                   p95_waiting=waits[ceil(0.95 * len(waits)) - 1] if waits else 0,
                   mean_response=fmean(r["response"] for r in rows) if rows else 0.0,
                   mean_turnaround=fmean(r["turnaround"] for r in rows) if rows else 0.0,
                   throughput=len(rows)/makespan if makespan else 0.0,
                   busy_time=busy, utilization=utilization,
                   mean_utilization=fmean(utilization), min_utilization=min(utilization),
                   max_utilization=max(utilization), utilization_std=pstdev(utilization),
                   migrations=migrations, migration_time=migrations*migration_cost)
    return Result(policy, cores, migration_cost, margin, rows, events, segments, metrics)
