"""Portable seeded integer workloads and explicit JSON input/output."""
import json
import random
from dataclasses import asdict
from pathlib import Path
from .simulator import Task, _integer

KINDS = ("balanced", "heterogeneous", "bursty")


def generate(kind="heterogeneous", count=120, seed=7):
    if kind not in KINDS:
        raise ValueError(f"unknown workload: {kind}")
    _integer(count, "count", 0)
    _integer(seed, "seed", 0)
    rng = random.Random(seed)
    tasks = []
    for i in range(count):
        if kind == "balanced":
            arrival, burst = i // 12, rng.randint(8, 12)
        elif kind == "heterogeneous":
            arrival = i // 12
            burst = rng.randint(30, 60) if rng.randrange(4) == 0 else rng.randint(1, 6)
        else:
            arrival = (i // 24) * 40 + rng.randint(0, 3)
            burst = rng.randint(2, 25)
        tasks.append(Task(f"P{i+1:03d}", arrival, burst))
    return tasks


def save(tasks, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps([asdict(t) for t in tasks], indent=2) + "\n")


def load(path):
    return [Task(**row) for row in json.loads(Path(path).read_text())]
