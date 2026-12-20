# Crusader Kings II 启动计时与对照实验

工具在游戏安装目录启动 CK2 3.3.5.1 (SOHY)，识别主菜单并点击 **Options**。计时终点为设置面板显示，总耗时包含启动策略的准备时间。工具继续观察地图加载，然后从菜单正常退出。

## 复测环境

- 在 Windows 10 x64 的交互式桌面上运行，保持 Steam 在线、游戏已退出。工具从本机 Steam 的 `Crusader Kings II` 安装目录启动 `CK2game.exe`。
- 本机桌面为 1920×1080，游戏使用英文、无边框和 1.0 倍界面缩放。画面识别按此布局校准。运行期间保持前台无遮挡，不要操作键鼠、锁屏或切换桌面。
- 使用 64 位 Python 3.12.16，依赖为 Pillow 13.0.0、NumPy 2.5.5 和 psutil 7.2.2。单独采集系统跟踪需要 Windows Performance Toolkit (WPT) 中的 `xperf`。冷测和跟踪需以管理员身份运行。
- 保持供电、电源计划、后台负载、网络、游戏设置及 DLC 和 MOD 选用情况一致。先完成首次启动提示。不要在批次中下载更新或改变游戏配置。

## 运行

从工作区根目录执行下列 PowerShell 命令。单次测量用于核对识别和退出流程，沿用当前缓存状态。

```powershell
python environment.py snapshot
python bench.py --out raw/single --variant baseline
```

`snapshot` 读取已有游戏日志、设置、程序与内容清单，在批次外运行。快照含程序和设置摘要、DLC 签名、DLC 与 MOD 描述文件清单摘要、压缩包数量和总大小。文件盘点只能说明安装情况，不能证明每项内容已启用。CPU 拓扑取自 [Windows CPU Set](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-system_cpu_set_information)，`efficiency_class` 较大的逻辑处理器偏重性能。可单独用 `python environment.py state` 读取缓存与全机磁盘计数。

下面各做两轮基准。**热测**先运行一次额外的基准作为热身，保留记录并从统计中剔除。批次续跑时也先热身。

```powershell
python experiments.py --out raw/warm-baseline --cache warm --variants baseline --rounds 2
```

**冷测会影响整台电脑。** 仅在允许释放系统文件缓存和待机页时执行下一条命令。每次启动前，工具调用 [SetSystemFileCacheSize](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-setsystemfilecachesize) 释放系统文件缓存，再通过 [MemoryPurgeStandbyList](https://github.com/winsiderss/systeminformer/blob/master/phnt/include/ntexapi.h) 释放待机页。其他程序随后可能需要重新读取数据，短时间变慢。此操作不重启、不清空应用工作集，也不能保证设备和所有软件缓存都已清空。`cache.json` 记录释放前后状态和耗时。

```powershell
python experiments.py --out raw/cold-baseline --cache cold --variants baseline --rounds 2 --authorize-cold
```

对照时，在 `--variants baseline` 后用空格追加待测方案名。每轮各方案运行一次，轮间改变执行顺序。冷、热测和独立复测分别使用新的 `--out` 目录。相同命令可续跑中断的批次，保留原始尝试并跳过已接受的轮次位置。配置变化或游戏异常退出会中止实验。

## 计时口径

`bench.py` 将 `GetProcessTimes` 返回的进程创建时间对齐到 Windows 高精度计数器 QPC。`result.json` 中的 `times_ms` 以该时刻为零点。屏幕事件取首次识别成功时的截图完成时刻，给出实际出现时间的上界。首帧依赖可辨认的画面，无法据此确定底层首次 Present。采样间隔中位数和最大值见 `capture_interval_ms`、`max_interval_ms`。

| 节点 | 观测方式 |
|---|---|
| `launcher_window`、`launcher_frame`、`play` | 若启动器出现，分别记录窗口可见、能辨认 Play 按钮和实际点击。 |
| `window`、`first_frame` | 记录游戏窗口可见和首次识别引擎盾牌画面。按加载文字变化划分视觉阶段，起止时间取相邻观测节点。 |
| `welcome`、`dismiss` | 遇到 Welcome 提示时选择 No Thank You。 |
| `menu`、`click`、`panel` | 识别可操作的主菜单，记录向前台游戏发送 Options 点击的时刻，再独立确认设置面板出现。此时读取进程累计 CPU 时间、峰值工作集和读写字节数。 |
| `ready` | 面板仍可见，Loading Graphics 字样消失，地图占据顶部和底部提示文字区域。底边动画可能还在收尾。`ready_total_ms` 含启动准备，可检查加载是否延后。 |
| `exit_ms`、`exit_code` | 返回主菜单，点击退出，记录从点击到进程结束的耗时及退出码。两项单列于 `result.json`。 |

## 读取结果

以下命令只根据已有记录重算汇总，不启动游戏或释放缓存。

```powershell
python experiments.py --out raw/warm-baseline --summarize
```

| 批次内文件 | 用途 |
|---|---|
| `plan.json`、`before.json` | 执行顺序、批次初始环境 |
| `r*/accepted.json` | 指向该轮该位置实际采用的尝试子目录 |
| 尝试目录中的 `result.json`、`after.json` | 单次启动记录与退出后的环境快照 |
| `runs.csv`、`stages.csv` | 逐次测量值与阶段起止时间 |
| `summary.csv` | 样本数、中位数、最小值、最大值及相对基准的降幅 |
| `pairs.csv` | 存在同轮对照时，列出相对基准节省的时间及点击响应差值 |

同一缓存条件内，以 `total_ms` 比较含启动准备的总耗时。降幅按 `100 × (基准中位数 − 方案中位数) / 基准中位数` 计算，负值表示变慢。另看 `panel_ms`（创建至面板）、`click_to_panel_ms`（点击至面板）和同轮差值，检查首次操作是否变慢。进程读写量包含可能命中缓存的请求。`system_read_through_exit_bytes` 统计到游戏退出为止，含其他进程的磁盘读取，归因时需结合跟踪。

## 性能跟踪与隐私

将 WPT 的 `xperf` 系统事件跟踪与正式计时分开采集。按进程标识和创建时刻对齐 ETW 与画面记录，结合 CPU 采样、线程切换、文件访问和磁盘事件判断等待是否落在关键路径上。并行线程的 CPU 时间与重叠的 I/O 延迟不能直接相加当作可节省的启动时间。

以下示例采集一次授权冷测。省去 `--authorize-cold` 即沿用当前缓存状态。离线解码所需的 .NET 和 TraceEvent 版本、输出字段及分析限制见 [跟踪说明](trace/README.md)。

```powershell
python trace/capture.py --out raw/diag --variant baseline --authorize-cold
python trace/analyze.py raw/diag/startup.etl raw/diag/result.json
```

ETL 可能包含其他进程、命令行和用户文件路径，截图可能包含个人信息。原始跟踪、截图与诊断记录只保存在本机工作区的 `raw/`，公开时仅使用去标识化的汇总。
