# 用 ETW 拆分一次启动

在仓库根目录的管理员 PowerShell 中执行。采集需要 Windows Performance Toolkit 的 `xperf` 和主计时工具的依赖。离线分析使用 Python、.NET 10 或 11 SDK（需要 .NET 10 运行时及目标包），直接引用本机 Visual Studio 18 Community 自带的 TraceEvent 3.2.6。若安装目录不同，把 `TRACE_EVENT_DIR` 环境变量指向包含 `Microsoft.Diagnostics.Tracing.TraceEvent.dll` 和 `Microsoft.Diagnostics.FastSerialization.dll` 的目录。

```powershell
python trace/capture.py --out raw/diag --variant baseline
python trace/analyze.py raw/diag/startup.etl raw/diag/result.json
```

采集使用新目录，一次只录一轮。默认沿用当前缓存状态。只有在同意释放全系统文件缓存与待机页时，才在采集命令追加 `--authorize-cold`。退出游戏后脚本停止内核跟踪并合并 ETL。若已有其他内核跟踪，先让原任务正常完成。只在本脚本已成功启动跟踪且被意外中断时，才手工执行 `xperf -d "$PWD\raw\diag\startup.etl"` 恢复。

ETL 记录全机事件，可能含其他程序的路径和命令行，和解码产物一起保留在本地 `raw/`。采样、调用栈和顺序写盘会增加开销。只在诊断轮启用，正式对照与独立复测均关闭。可在 WPA 打开 ETL 复核。

## 读数

分析脚本选择本轮 PID 的 `CK2game.exe` 进程创建事件作为零点，按计时记录中的相对毫秒切分，到 Options 面板出现为止。分析遇到丢事件或追踪过早结束会报错。输出位于本轮记录旁的 `etw/`。

- `summary.json` 记录进程、主线程、起点和总量。`events.tsv` 保留解码出的相关事件。第一条线程创建事件确定主线程。
- `timeline.csv` 中 `all` 为全程，编号行按视觉节点划分，`s0` 起每行一秒。所有时间单位均为微秒。只在同一种划分内求和。文件读、硬缺页、磁盘读按事件发起或完成所在区间归类，异步操作可能跨阶段。
- `cpu` 是所有游戏线程在逻辑处理器上的调度时间总和，可超过墙钟时间。`running` 是主线程已调度时间，含其间打断该线程的中断。`ready` 表示可运行但尚未调度。`blocked` 从等待换出到首次就绪事件，`unsplit` 表示缺少就绪事件，无法拆分。进程创建到线程就绪之间也可能存在未分配的时间。
- `threads.csv` 按线程列出各状态时间，`processors.csv` 把实际调度时间分到阶段、线程和逻辑处理器。与 `environment.py` 的实际 CPU 拓扑对应。
- `hotspots.csv` 按阶段分别汇总所有线程和主线程的 CPU 采样。`module` 和 `leaf` 使用采样指令所在模块及其相对地址，`CK2_frame` 使用本次调用栈距离采样点最近的游戏帧。三个视角共享样本。无符号时不根据地址猜函数名。
- `waits.csv` 记录主线程等待原因编号、就绪时的执行上下文、恢复运行时的游戏帧和总计、最长时长。`dpc` 取自 ReadyThread 标志。其他上下文按该处理器最近一次切换到的线程归类，其中 `game_on_cpu/` 后跟游戏线程号。该上下文里可能包含中断处理，不能直接断定具体唤醒者。
- `resources.csv` 按阶段和目录分组。`files.csv` 按首次观测顺序列出具体游戏文件，`packages.csv` 选出 DLC、MOD 和压缩包。按 Windows 默认规则忽略路径大小写。打开尝试、非负完成状态、文件读请求量分别见 `open`、`open_ok`、`read_bytes`。`paging_read_bytes` 是读请求中标有分页 I/O 的部分。比对包读取量时用两者之差，避免将分页操作叠加到应用读请求上。文件访问相同是内容核对的证据之一，不能单独证明扩展已启用。
- `disk_bytes` 统计能归到游戏线程的磁盘读完成字节数，`other_disk_bytes` 是另由系统等线程完成且路径属于游戏的读。缓存命中与预读会使逻辑、物理字节数不同。`fault` 是硬缺页次数。各项 `*_us` 表示该类请求累计延迟，存在并行和重叠。`disk_overlap` 只统计上述磁盘读区间并集与主线程确认阻塞区间的交集，无法证明阻塞必由读盘引发。

## 跨轮诊断

对已分析的启动目录执行下列命令。输出的 `archives.csv` 按 ZIP 列出各轮非分页读字节数，空白表示未观测到该路径。`prewindow.csv` 对比首个窗口可见前的主线程状态和就绪上下文。跳过启动器的实验以游戏窗口为首个窗口，两种路径在窗口前执行的工作不同。

```powershell
python trace/compare.py raw/trace-base-cold raw/trace-base-warm raw/trace-direct --out raw/trace-comparison
```

各轮 `etw/` 内的 `prewindow_modules.csv` 每 250 毫秒统计主线程与其他线程采样模块，`prewindow_sites.csv` 给出主线程每个最近游戏帧的首末采样时刻，`prewindow_stacks.csv` 汇总主线程调用栈。采样持续出现只说明代码反复执行。跟踪未专门启用网络事件，无法证明等待特定网络响应。

可在 Visual Studio 开发者 PowerShell 运行下列命令，以同一台机器上对应版本的系统 DLL 导出表核对函数入口。RVA 位于某个导出入口之后不能单独证明所属函数，需结合间距和调用栈判断。

```powershell
dumpbin /exports "$env:SystemRoot\System32\ntdll.dll" | Select-String 'Rtl(AcquireSRWLockExclusive|ReleaseSRWLockExclusive|QueryPerformanceCounter)'
```
