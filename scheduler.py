"""Compare two dispatch policies on a deterministic, single-CPU workload."""

import argparse
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re


@dataclass(frozen=True)
class Job:
    name: str
    arrival: int
    priority: int
    phases: tuple[int, ...]


@dataclass
class JobState:
    job: Job
    ready_at: int
    remaining: int
    phase: int = 0
    service: int = 0
    waiting: int = 0
    first_run: int | None = None
    completion: int | None = None


@dataclass(frozen=True)
class JobResult:
    name: str
    service: int
    waiting: int
    response: int | None
    turnaround: int | None


@dataclass(frozen=True)
class Result:
    trace: tuple[str | None, ...]
    switches: int
    jobs: tuple[JobResult, ...]


SCENARIOS = {
    'cpu-pair': (Job('A', 0, 0, (6,)), Job('B', 0, 1, (6,))),
    'urgent-arrival': (Job('bulk', 0, 1, (8,)), Job('urgent', 1, 0, (2,))),
    'sleep-and-wake': (Job('A', 0, 1, (1, 2, 2)), Job('B', 1, 0, (1,))),
    'saturated': (Job('A', 0, 0, (100,)), Job('B', 0, 1, (100,))),
}


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('duplicate key in workload object')
    return result


def load_workload(path: Path) -> tuple[Job, ...]:
    """Read the documented JSON workload format."""
    entries = json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique_object)
    if not isinstance(entries, list) or not 1 <= len(entries) <= 64:
        raise ValueError('workload must be a JSON array with 1 to 64 jobs')
    jobs = []
    fields = {'name', 'arrival', 'priority', 'phases'}
    for index, entry in enumerate(entries, 1):
        if not isinstance(entry, dict) or entry.keys() != fields:
            raise ValueError(f'job {index}: expected name, arrival, priority and phases')
        name, arrival, priority, phases = (entry[key] for key in ('name', 'arrival', 'priority', 'phases'))
        if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,23}', name) or name == 'idle':
            raise ValueError(f'job {index}: name must be an ASCII identifier of 1 to 24 characters, excluding idle')
        if any(type(value) is not int or not 0 <= value <= 10_000 for value in (arrival, priority)):
            raise ValueError(f'job {index}: arrival and priority must be integers from 0 to 10000')
        if (not isinstance(phases, list) or not 1 <= len(phases) <= 33 or len(phases) % 2 != 1
                or any(type(phase) is not int or not 1 <= phase <= 10_000 for phase in phases)):
            raise ValueError(f'job {index}: phases must be an odd-length array of 1 to 33 positive integers (max 10000)')
        jobs.append(Job(name, arrival, priority, tuple(phases)))
    return tuple(jobs)


def simulate(jobs: tuple[Job, ...], policy: str, quantum: int, ticks: int) -> Result:
    """Run up to ticks, treating phases as CPU, sleep, CPU, ... CPU."""
    if not jobs or len({job.name for job in jobs}) != len(jobs):
        raise ValueError('job names must be unique and at least one job is required')
    for job in jobs:
        if (not job.name or job.arrival < 0 or job.priority < 0
                or len(job.phases) % 2 != 1 or any(length <= 0 for length in job.phases)):
            raise ValueError(f'invalid job: {job.name!r}')
    if policy not in ('fixed', 'round-robin') or quantum < 1 or ticks < 1:
        raise ValueError('unknown policy or invalid quantum/tick count')

    states = [JobState(job, job.arrival, job.phases[0]) for job in jobs]
    ready: list[JobState] = []
    expired: JobState | None = None
    slice_used = 0
    trace: list[str | None] = []
    for tick in range(ticks):
        # Simultaneous arrivals and wakeups enter in workload order. A job
        # whose slice just expired joins after them at the same boundary.
        ready.extend(state for state in states if state.ready_at == tick)
        if expired is not None:
            ready.append(expired)
            expired = None
        if not ready:
            trace.append(None)
            continue

        if policy == 'fixed':
            # min preserves ready-queue order for equal priorities.
            chosen = min(ready, key=lambda state: state.job.priority)
        else:
            chosen = ready[0]
            slice_used += 1
        trace.append(chosen.job.name)
        for state in ready:
            if state is not chosen:
                state.waiting += 1
        if chosen.first_run is None:
            chosen.first_run = tick
        chosen.service += 1
        chosen.remaining -= 1

        if chosen.remaining == 0:
            ready.remove(chosen)
            slice_used = 0
            phases = chosen.job.phases
            if chosen.phase + 1 == len(phases):
                chosen.completion = tick + 1
                if all(state.completion is not None for state in states):
                    break
            else:
                chosen.ready_at = tick + 1 + phases[chosen.phase + 1]
                chosen.phase += 2
                chosen.remaining = phases[chosen.phase]
        elif policy == 'round-robin' and slice_used == quantum:
            expired = ready.pop(0)
            slice_used = 0

    results = tuple(JobResult(
        state.job.name, state.service, state.waiting,
        None if state.first_run is None else state.first_run - state.job.arrival,
        None if state.completion is None else state.completion - state.job.arrival,
    ) for state in states)
    switches = sum(a is not None and b is not None and a != b for a, b in zip(trace, trace[1:]))
    return Result(tuple(trace), switches, results)


def bounded_int(option: str) -> int:
    value = int(option)
    if not 1 <= value <= 10_000:
        raise argparse.ArgumentTypeError('expected an integer from 1 to 10000')
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    input_group = parser.add_mutually_exclusive_group()
    input_group.add_argument('--scenario', choices=SCENARIOS, help='built-in workload (default: cpu-pair)')
    input_group.add_argument('--workload', type=Path, help='JSON file describing custom jobs')
    parser.add_argument('--quantum', type=bounded_int, default=2, help='round-robin slice length')
    parser.add_argument('--ticks', type=bounded_int, default=12, help='observation limit')
    parser.add_argument('--json', action='store_true', help='write traces and metrics as JSON')
    args = parser.parse_args()

    scenario = 'custom' if args.workload else args.scenario or 'cpu-pair'
    try:
        jobs = load_workload(args.workload) if args.workload else SCENARIOS[scenario]
        results = {policy: simulate(jobs, policy, args.quantum, args.ticks)
                   for policy in ('fixed', 'round-robin')}
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        report = {
            'scenario': scenario,
            'quantum': args.quantum,
            'ticks_limit': args.ticks,
            'workload': [asdict(job) for job in jobs],
            'policies': {policy: asdict(result) for policy, result in results.items()},
        }
        print(json.dumps(report, indent=2))
        return

    missing = '-'
    print(f'{scenario} | quantum={args.quantum} | up to {args.ticks} ticks')
    for policy, result in results.items():
        print(f'\n{policy} | task-to-task switches={result.switches}')
        print('trace:', ' '.join(name if name is not None else 'idle' for name in result.trace))
        print(f'{"job":<12} {"CPU":>5} {"wait":>5} {"response":>8} {"turnaround":>10}')
        for job in result.jobs:
            response = job.response if job.response is not None else missing
            turnaround = job.turnaround if job.turnaround is not None else missing
            print(f'{job.name:<12} {job.service:>5} {job.waiting:>5} {response:>8} {turnaround:>10}')


if __name__ == '__main__':
    main()
