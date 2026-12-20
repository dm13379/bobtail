# Bobtail 双路 USB PD 集线器

24 V、6 A 输入，四个输出口的额定总功率为 105 W。电脑口仅用于数据。第一级 USB5744 接两个 USB-C 输出和第二级 USB5744，第二级接两个 USB-A 输出及全尺寸 SD 读卡器。[设计需求](task.md)明确排除固件，PD 协商、供电控制和状态显示仍需 STM32 程序。打样前请先读[检查报告](hardware/checks.md)。

## 交付物

| 用途 | 文件 |
|---|---|
| 原理图 | [逐脚 PDF](hardware/schematic.pdf) · [tscircuit SVG](hardware/bobtail-schematic.svg) |
| tscircuit | [默认入口](index.circuit.tsx) · [Circuit JSON](hardware/bobtail.circuit.json) · [板图](hardware/bobtail-pcb.png) · [工具说明](docs/tscircuit.md) |
| PCB | [KiCad 10 工程](hardware/Bobtail.kicad_pro) · [布线板](hardware/Bobtail.kicad_pcb) · [锁定布线](hardware/routes.json) |
| 制造与装配 | [Gerber 和钻孔](hardware/Bobtail-fab.zip) · [贴片坐标](hardware/Bobtail-pos.csv) · [正面](hardware/Bobtail-front.png) · [背面](hardware/Bobtail-back.png) |
| 采购 | [物料表](hardware/BOM.csv) · [库存例外](hardware/stock-exceptions.csv) · [查询口径](docs/sourcing.md) |
| 设计检查 | [电气](hardware/electrical.md) · [装配间隙](hardware/placement.txt) · [电源压降](hardware/power-check.md) · [KiCad DRC](hardware/drc.json) |
| 差分布线 | [阻抗与几何](hardware/differential.md) · [逐对线长](hardware/differential.csv) · [完整链路差长](hardware/differential-channels.csv) · [偏离目标几何的线段](hardware/differential-exceptions.csv) |

## 从锁定布线复现

在 Windows 项目根目录使用 PowerShell、Bun 1.5.0、Python 3.12 和 KiCad 10。程序优先读取 `KICAD_CLI`，然后查找 PATH，最后尝试 `C:\Program Files\KiCad\10.0\bin\kicad-cli.exe`。

```powershell
bun install --frozen-lockfile
bun run fabricate
```

`fabricate` 从 `src/parts.ts` 生成元件和绝对焊盘数据，读取 `hardware/routes.json`，调用 KiCad 重新填铜并检查。未连通或出现 DRC 错误时命令失败，停止本次导出。成功后从 `build/replay/` 取板文件、DRC 结果、双面预览、坐标与制板压缩包。此命令无需 C++ 编译器或额外 Python 包。

**制板设置**为 100 × 80 mm、1.6 mm 四层、JLC04161H-7628、外层 1 oz、内层 0.5 oz、沉金、树脂塞孔并电镀盖帽。与板厂确认外层 USB 差分目标 90 Ω 和阻抗测试。四层铜、双面阻焊、锡膏、丝印、板框，以及分开的 PTH 和 NPTH 钻孔共用左下角原点。槽孔以 Excellon 铣槽指令导出。

## 编辑与重布

1. 在 [src](src/) 的功能模块修改电路、封装或位置，按[坐标约定](task-README-before.md)填写。运行 `.\node_modules\.bin\tsci.exe dev index.circuit.tsx` 查看 tscircuit 源。原理图 PDF 和 KiCad 板都由同一组器件生成，直接修改导出文件会在下次导出时丢失。
2. 重新布线需 Visual Studio C++17 工具链，Python 脚本会自动调用编译器。用 `python -m pip install -r requirements.txt` 一次安装数值计算、几何和 PDF 依赖。
3. 位置改变时先复核 [SS 极性表](src/polarity.ts)，移除不再适用的映射。执行 `bun run parts` 和 `python -X utf8 tools/diff.py --propose`，人工核对 `build/diff-swaps.json` 后更新极性表。仅允许对支持极性反转的 SuperSpeed 通道逐对调整。
4. [通用布线程序](tools/router.py)使用 0.10 mm 网格。其 `breakout` 函数按固定坐标引出 J150 的 CC1、VBUS，U450 的 BUCK_EN 和 U550 的 C1_PWR。若移动这三个器件、R457 或附近阻容，先修改这些扇出的坐标。
5. 运行 `bun run reroute`。此命令依次生成数据、检查装配与电气连接，调用 `diff.py`、`pwrroute.py`、`router.py` 布设差分、电源及余下信号，再将候选板与 DRC 写入 `build/candidate/`。检查 `build/diff.csv`、`build/power-report.json` 和板上回流路径。手工复核后方可用 `Copy-Item build/routes.json hardware/routes.json` 替换锁定布线。
6. 更新交付目录时在 PowerShell 7 中按下列顺序执行。PDF 使用 Windows 等线和 Consolas 字体，库存查询需联网。生产铜层以 KiCad 填铜和 Gerber 为准。

```powershell
bun run tools/tsci.ts &&
python -X utf8 tools/schematic.py &&
python -X utf8 tools/bom.py &&
python -X utf8 tools/pcb.py --routes hardware/routes.json --fabricate &&
bun run tools/pcb_preview.ts hardware
```

## 分项复核

先运行 `bun run parts`。下列布线检查从锁定数据读取铜层，电阻估算另存 `build/power-dc.json`。

| 项目 | 命令 |
|---|---|
| tscircuit 放置 | `bun run tools/tsci.ts --placement`，再运行 `.\node_modules\.bin\tsci.exe check placement build/placement.circuit.json`。将 `placement` 子命令换为 `schematic-placement` 或 `routing-difficulty` 可检查原理图或布线难度。 |
| 输入与稳压预算 | `bun run tools/reg_budget.ts` |
| 成板电源路径压降估算 | `python -X utf8 tools/pwrroute_dc.py --routes hardware/routes.json --report hardware/power-check.md` |
| 差分几何表 | `python -X utf8 tools/diff_report.py hardware/routes.json` |
| 阻抗模型与公差扫描 | `python -X utf8 tools/diff_impedance.py 0.215 0.135 --sweep` |

## 电路说明

[输入保护、稳压与功率预算](docs/reg.md) · [电脑口](docs/host.md) · [集线器级联](docs/hubs.md) · [双路 PD 电源](docs/power.md) · [USB-C 输出保护和 VCONN](docs/pdc.md) · [USB-A 与 BC1.2](docs/usba.md) · [SD 读卡器](docs/sd.md) · [主控、SWD 和指示灯](docs/mcu.md)
