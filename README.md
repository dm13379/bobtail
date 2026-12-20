# 双路独立 USB PD 自供电 USB 3.2 Gen 1 Hub

**请先阅读 [设计验证报告](VERIFICATION.md)。** 105 W 是四口同时输出的设计目标。`review-NOT-FOR-PRODUCTION/` 中的 Gerber 和钻孔文件仅供评审，请勿下单投产。

用 KiCad 10 打开 [Hub.kicad_pro](Hub.kicad_pro)。从 [顶层原理图](Hub.kicad_sch) 进入七张子图，板文件为 [Hub.kicad_pcb](Hub.kicad_pcb)。保留工程目录下的库表和 `libs/`。采购时结合 [BOM](BOM.csv) 与 [例外清单](BOM-exceptions.csv) 核对型号和即时库存。

## 设计与软件依赖

[输入与电源预算](docs/power.md)、[PD 通道](docs/pd.md)、[上行防反灌](docs/up.md)、[Hub 配置](docs/hub.md)、[下行接口](docs/ports.md)、[读卡器](docs/sd.md) 和 [叠层](docs/stack.md) 分别说明各模块的依据和验证事项。

STM32 需按 [MCU 接口](docs/mcu.md) 实现双路 PD 策略、控制时序和指示灯。**两个 USB-A 连接灯依赖主机服务**。服务须读取二级 Hub 的 USB 2.0 和 SuperSpeed 端口状态，按物理口合并连接位，再经一级 Hub 端口 4 上的 MCU 维护接口发送 HID 报告。缺少服务、主机离线或挂起时，MCU 无法获知完整连接状态。固件与主机服务均未随工程提供。

## 在 Windows 上重新生成

生成器会覆盖工程输出。先保留手工修改，在工作副本根目录运行 PowerShell。设计源为 `modules/` 中的模块和自定义封装，模块接口见 [交接约定](task-README-before.md)。

- 安装 KiCad 10.0、配套标准封装库和随附 Python。确保 `kicad-cli` 指向该版本，或使用默认安装路径。自定义标准库路径可设置 `KICAD10_FOOTPRINT_DIR`。
- 安装 Visual Studio Build Tools 的 MSVC x64/x86 C++ 工具与 Windows SDK。`router.py` 通过 `vswhere.exe` 定位编译器，按 C++17 编译 `router.cpp`。
- 系统 Python 3 用于原理图、采购和分析。板级操作使用能导入 `pcbnew` 的 KiCad Python。两个环境各自需要 Shapely 2。下方第二条安装命令仅将 KiCad 调整走线所需的 Shapely 装入工程内的 `.si/`，沿用 KiCad 随附的 NumPy。

```powershell
python -m pip install requests numpy scipy shapely==2.2.0
& 'C:/Program Files/KiCad/10.0/bin/python.exe' -m pip install --target .si --no-deps shapely==2.2.0
$kpy = 'C:\Program Files\KiCad\10.0\bin\python.exe'
python schematic.py
python bom.py --snapshot
python power_budget.py
python impedance.py
& $kpy pcb.py
python dc_drop.py
python release.py
```

`schematic.py` 在 `reports/` 输出初步 ERC、网表和 PDF，并比对导出的网络。`--snapshot` 复用已有采购快照，在线更新时运行 `python bom.py`。功率与阻抗脚本将计算结果打印至终端。

`pcb.py` 完成布局后依次调用 `router.py` 布线、`tune.py` 调整 USB 走线、`pdn.py` 加强供电路径，填充铜区后保存。手工修改板文件后，也要先重新填充铜区并保存。`dc_drop.py` 从系统 Python 调用默认安装路径下的 KiCad Python 提取几何，独立计算压降并写入 `docs/dc-drop.md`。如 KiCad 安装位置不同，需同步修改该脚本的 `KICAD` 路径和上述命令。

`release.py` 将检查结果和评审输出写入 `review-NOT-FOR-PRODUCTION/`。若命令返回非零，先检查该目录中的 `summary.json` 和各项日志。任何规则报告项或导出失败都会触发非零退出。仅在当前板文件已成功生成对应的 `drc.json` 后运行 `& $kpy measure_routes.py`，更新 `docs/routes.md` 和 `docs/routes.csv`。改板后应同步更新验证报告。
