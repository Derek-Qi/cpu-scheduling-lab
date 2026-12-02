# Scheduling and interrupt state in an early µC/OS lab

[中文](#中文)

This operating systems coursework used an instructor-provided early µC/OS kernel to explore a practical question. How does a scheduling policy change when tasks run, and what machine state must survive a task switch? The coursework explored task control blocks (PCBs), scheduling, ready queues, wait queues, and task creation in independent experiments. AI tools assisted with implementation, verification, and writing. [Historical background by Jean J. Labrosse](https://emunix.emich.edu/~shaynes/625/fa10/ucos1/050502.pdf)

## The interrupt bug

In the PCB variant, leaving a critical section always enabled maskable interrupts. A caller that entered with the interrupt-enable flag (IF) clear could therefore resume with it set. In DOSBox-X, probes of the guest CPU reported four failures before the change, covering semaphore initialization, the timer tick body, scheduling without a switch, and a software interrupt handler.

The revision saves IF for each critical-section entry and restores that value on exit. At the end of a timer interrupt, the C scheduler now returns its decision before the assembly routine switches stacks. This removes the assembly routine’s dependence on a fixed size for the C call frame.

The December 2, 2026 coursework run reported 20 passing PCB checks. They included nested critical sections, a software interrupt handler, and restoration of both IF values when a task resumed after timer-driven wakeup. The full coursework verifier completed 14 stages, including two runs of a freshly built DOS demo. Each run recorded three periodic task updates and checked the restored values of three interrupt vectors. These results apply to the tested variants and DOSBox-X setup. Physical hardware and other interrupt interleavings remain unverified.

## Reproduce the policy comparison

The Python lab runs fixed priority and global round robin on the same synthetic workloads. Run the commands from the directory that contains `scheduler.py`. [Setup and model assumptions](README.md)

| Workload | Fixed priority | Global round robin |
| --- | --- | --- |
| Two CPU-bound tasks arrive together | B first runs at tick 6, with one task-to-task switch overall | With a two-tick slice, B first runs at tick 2, with five switches overall |
| An urgent task arrives while a bulk task is running | The urgent task starts on arrival | With a four-tick slice, the urgent task waits three ticks |

The earlier first run in the default scenario leaves B’s total ready wait unchanged at six ticks. The second scenario shows why immediate priority preemption matters for some workloads. The model uses ticks as units of simulated time and does not charge for context switching. [Scheduling metrics and policy background](https://pages.cs.wisc.edu/~remzi/OSTEP/cpu-sched.pdf)

```sh
python scheduler.py --scenario cpu-pair --quantum 2
python scheduler.py --scenario urgent-arrival --quantum 4
python -m unittest discover -v
```

This repository contains the independently implemented Python model, its synthetic workloads and tests, and this case study under [MIT](LICENSE). The instructor archive, derivative kernel source, DOS tools, binaries, and internal logs stay with the coursework. Public redistribution rights for the supplied kernel archive remain unconfirmed.

## 中文

这项操作系统课程实验以教师提供的早期 µC/OS 内核为起点，研究调度策略怎样影响任务何时运行，以及任务切换时哪些机器状态必须保留。任务控制块（PCB）、调度、就绪队列、等待队列和任务创建分别在独立变体中实验。实现、验证和文档写作使用了 AI 协助。 [Jean J. Labrosse 的历史文章](https://emunix.emich.edu/~shaynes/625/fa10/ucos1/050502.pdf)

### 中断状态修复

PCB 变体的旧代码每次退出临界区都会开启可屏蔽中断。这样一来，进入时已经关闭中断的调用者也可能在返回后被打断。修复前，DOSBox-X 中读取客户机中断允许标志（IF）的探针发现四项失败，涉及信号量初始化、时钟 tick 处理、未发生切换的调度调用，以及软件中断处理函数。

修复后，每次进入临界区都会保存当时的 IF，退出时恢复对应值。定时中断退出时，C 调度函数先返回选择结果，汇编再按需切换任务栈，去掉了对固定 C 栈帧大小的依赖。

2026 年 12 月 2 日的课程复验中，PCB 专项报告 20 条通过，覆盖嵌套临界区、软件中断处理，以及定时器唤醒任务后两种 IF 值的恢复。课程完整验证跑完 14 个阶段，其中两次从新编译的 DOS 演示都记录了三次周期任务更新，并回读验证了三个恢复后的中断向量。结论适用于已测的独立变体和 DOSBox-X 配置。真实硬件与其他中断交错仍待验证。

### 复现调度取舍

在含有 `scheduler.py` 的目录运行上面的两条实验命令，即可用相同负载对比固定优先级和全局轮转。 [运行说明和模型假设](README.md)

| 负载 | 固定优先级 | 全局轮转 |
| --- | --- | --- |
| 两个计算任务同时到达 | B 在第 6 个 tick 首次运行，全程切换 1 次 | 时间片为 2 时，B 在第 2 个 tick 首次运行，全程切换 5 次 |
| 后台任务运行期间到达一个紧急任务 | 紧急任务立即运行 | 时间片为 4 时，紧急任务等待 3 个 tick |

默认场景中，B 的首次响应提前了，就绪等待累计仍是 6 个 tick。第二个场景则说明，有些负载更重视高优先级任务的即时抢占。tick 是模拟时间单位，模型未计入上下文切换耗时。 [调度指标与策略参考](https://pages.cs.wisc.edu/~remzi/OSTEP/cpu-sched.pdf)

本仓库以 [MIT 许可](LICENSE) 提供独立编写的 Python 模型、合成负载、测试和本文。教师原始资料、衍生内核源码、DOS 工具、二进制和内部日志保留在课程项目中。教师提供的内核压缩包能否公开分发，仍缺少明确的授权依据。
