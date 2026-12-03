# Scheduler Policy Lab

Run the same single-CPU workload under preemptive fixed priority and global round robin. Compare which task runs at each tick, how long each task waits, and when it first gets CPU time.

The lab is a portable companion to an operating systems coursework project about early µC/OS. It runs a standalone Python model. The coursework kernel and the real-mode DOS experiments have their own source and evidence.

[Bilingual case study / 双语案例研究](CASE-STUDY.md)

## Run it

Use Python 3.10 or newer. The lab uses the standard library.

```sh
python scheduler.py
python scheduler.py --scenario urgent-arrival --quantum 4
python scheduler.py --scenario saturated --quantum 1 --ticks 10
python scheduler.py --scenario sleep-and-wake --json
python scheduler.py --workload examples/mixed-workload.json --quantum 4 --ticks 20 --json
python -m unittest discover -v
```

The [sample workload](examples/mixed-workload.json) starts a bulk task, then introduces two higher-priority tasks that sleep and wake at different times. Run it with both policies by passing the file once. With a four-tick round-robin slice, the sensor starts three ticks after arrival. Under fixed priority it starts immediately. Both policies finish the same 15 CPU ticks of work.

For your own workload, use a UTF-8 JSON array with 1 to 64 objects. Each job has four fields:

| Field | Accepted value |
| --- | --- |
| `name` | A unique, case-sensitive name of 1 to 24 characters. Start with an ASCII letter, then use letters, digits, underscores or hyphens. Reserve `idle` for idle slots. |
| `arrival`, `priority` | Integers from 0 to 10,000. Smaller priority numbers rank higher under fixed priority. |
| `phases` | An odd-length array of 1 to 33 integers from 1 to 10,000. Alternate CPU ticks and sleep ticks, ending with CPU ticks. |

`--scenario` and `--workload` are alternatives. Use `--ticks` to set the observation limit, especially when a job arrives after the default 12 ticks. The JSON output includes the input workload, both traces and both metric sets. `null` is an idle slot in a trace, or a response or turnaround time that has not yet been observed.

| Workload | Fixed priority | Round robin |
| --- | --- | --- |
| Two jobs each need six CPU ticks, both arriving at tick zero | B first runs at tick 6. There is one task switch. | With a two-tick slice, B first runs at tick 2. There are five task switches. |
| An urgent job arrives one tick after a bulk job | The urgent job starts immediately. | With a four-tick slice, the urgent job waits three ticks. |
| A sleeps for two ticks after its first CPU tick | B runs at tick 1. The CPU is idle at tick 2. A wakes at tick 3. | Both policies produce the same trace for this workload. |
| Both jobs need 100 ticks, observed for ten ticks | B receives zero CPU ticks in the observation window. | With a one-tick slice, each job receives five CPU ticks. |

## Model

Smaller priority numbers rank higher. The fixed policy chooses the highest-ranked ready job at every tick, with FIFO order for ties. Round robin uses one FIFO queue and ignores priority. Arrivals and wakeups at the same tick enter in workload order. They enter before any job with a slice that expired at that boundary. The model stops after all jobs finish or the tick limit is reached.

Response is the first dispatch tick minus arrival. Ready waiting counts ticks spent ready while another job ran. Turnaround is the finish boundary minus arrival. A switch is a change between two adjacent non-idle task ticks. The idle period is visible in the trace. Dispatch and switching consume zero simulated time, and sleep has a predefined duration. These examples measure model behavior in ticks. They do not predict hardware latency, establish kernel correctness, or prove permanent starvation.

The dispatch policies and metrics are described in [Operating Systems: Three Easy Pieces, Scheduling: Introduction](https://pages.cs.wisc.edu/~remzi/OSTEP/cpu-sched.pdf). The implementation and workloads in this directory were written for this lab.

## 中文导览

这个实验让固定优先级与全局轮转运行同一组任务。默认场景中，轮转让 B 的首次运行从第 6 个 tick 提前到第 2 个 tick，任务间切换从 1 次增加到 5 次。换成高优先级任务晚到的场景，固定优先级会立即抢占，轮转则等当前时间片结束。

直接运行 `python scheduler.py` 看逐 tick 轨迹。用 `--workload examples/mixed-workload.json` 加载自己的任务清单，加上 `--json` 同时导出任务参数、两份轨迹和指标。DOS 上的 C 与汇编实验有独立的验证记录。

## Development note

This lab was developed with AI assistance.

## License

[MIT](LICENSE) applies to this standalone lab. It contains no instructor archive, legacy kernel source, compiler, emulator, executable, or coursework build log.
