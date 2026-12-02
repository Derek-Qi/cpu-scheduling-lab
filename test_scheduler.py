import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from scheduler import Job, SCENARIOS, simulate


class SchedulingTests(unittest.TestCase):
    def test_cpu_pair_shares_service_earlier_with_round_robin(self):
        jobs = SCENARIOS['cpu-pair']
        priority = simulate(jobs, 'fixed', 2, 12)
        round_robin = simulate(jobs, 'round-robin', 2, 12)
        self.assertEqual(''.join(priority.trace), 'AAAAAABBBBBB')
        self.assertEqual(''.join(round_robin.trace), 'AABBAABBAABB')
        self.assertEqual((priority.jobs[1].response, round_robin.jobs[1].response), (6, 2))
        self.assertEqual((priority.switches, round_robin.switches), (1, 5))

    def test_high_priority_arrival_preempts_only_under_fixed_priority(self):
        jobs = SCENARIOS['urgent-arrival']
        priority = simulate(jobs, 'fixed', 4, 12)
        round_robin = simulate(jobs, 'round-robin', 4, 12)
        self.assertEqual(priority.trace[:4], ('bulk', 'urgent', 'urgent', 'bulk'))
        self.assertEqual(round_robin.trace[:5], ('bulk', 'bulk', 'bulk', 'bulk', 'urgent'))
        self.assertEqual((priority.jobs[1].response, round_robin.jobs[1].response), (0, 3))

    def test_sleep_is_neither_cpu_service_nor_ready_waiting(self):
        jobs = SCENARIOS['sleep-and-wake']
        for policy in ('fixed', 'round-robin'):
            with self.subTest(policy=policy):
                result = simulate(jobs, policy, 2, 12)
                self.assertEqual(result.trace, ('A', 'B', None, 'A', 'A'))
                self.assertEqual((result.jobs[0].service, result.jobs[0].waiting), (3, 0))
                self.assertEqual(result.jobs[0].turnaround, 5)
                self.assertEqual(result.switches, 1)

    def test_arrival_queues_before_expired_slice(self):
        jobs = (Job('A', 0, 0, (3,)), Job('B', 1, 1, (1,)))
        self.assertEqual(simulate(jobs, 'round-robin', 1, 5).trace, ('A', 'B', 'A', 'A'))

    def test_horizon_distinguishes_unserved_and_unfinished_jobs(self):
        jobs = SCENARIOS['saturated']
        priority = simulate(jobs, 'fixed', 1, 10)
        round_robin = simulate(jobs, 'round-robin', 1, 10)
        self.assertEqual(priority.jobs[1].service, 0)
        self.assertIsNone(priority.jobs[1].response)
        self.assertEqual(round_robin.jobs[1].service, 5)
        self.assertEqual(round_robin.jobs[1].response, 1)
        self.assertIsNone(round_robin.jobs[1].turnaround)

    def test_json_cli_keeps_trace_and_workload_together(self):
        script = Path(__file__).with_name('scheduler.py')
        command = [sys.executable, str(script), '--scenario', 'sleep-and-wake', '--json']
        data = json.loads(subprocess.check_output(command))
        self.assertEqual(data['workload'][0]['phases'], [1, 2, 2])
        self.assertEqual(data['policies']['fixed']['trace'], ['A', 'B', None, 'A', 'A'])

    def test_custom_workload_cli_compares_same_jobs_without_local_paths(self):
        folder = Path(__file__).parent
        workload = folder / 'examples' / 'mixed-workload.json'
        command = [sys.executable, str(folder / 'scheduler.py'), '--workload', str(workload),
                   '--quantum', '4', '--ticks', '20', '--json']
        raw = subprocess.check_output(command)
        result = json.loads(raw)
        self.assertEqual(result['scenario'], 'custom')
        self.assertEqual(result['workload'], json.loads(workload.read_text(encoding='utf-8')))
        self.assertNotIn(str(workload).encode(), raw)
        fixed = result['policies']['fixed']
        round_robin = result['policies']['round-robin']
        self.assertEqual(fixed['trace'][:3], ['batch', 'sensor', 'batch'])
        self.assertEqual(round_robin['trace'][:5], ['batch', 'batch', 'batch', 'batch', 'sensor'])
        self.assertEqual([job['service'] for job in fixed['jobs']], [8, 3, 4])
        self.assertEqual([job['service'] for job in round_robin['jobs']], [8, 3, 4])

    def test_custom_workload_rejects_ambiguous_values(self):
        script = Path(__file__).with_name('scheduler.py')
        job = {'name': 'A', 'arrival': 0, 'priority': 0, 'phases': [1]}
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'jobs.json'
            for content, message in (
                (json.dumps([dict(job, arrival=True)]), b'arrival and priority'),
                (json.dumps([job, job]), b'job names must be unique'),
                ('[{"name":"A","arrival":0,"priority":3,"priority":1,"phases":[1]}]',
                 b'duplicate key'),
            ):
                with self.subTest(content=content):
                    path.write_text(content, encoding='utf-8')
                    result = subprocess.run([sys.executable, str(script), '--workload', str(path), '--json'],
                                            capture_output=True, check=False)
                    self.assertEqual(result.returncode, 2)
                    self.assertEqual(result.stdout, b'')
                    self.assertIn(message, result.stderr)


if __name__ == '__main__':
    unittest.main()
