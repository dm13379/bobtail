# 模块交接约定

执行用户的 AGENTS.md，按 TASK.MD 验收，任务顺序见 PLAN.md。各模块只编辑自己负责的文件。先向集成人确认跨模块网络名、位号范围和布局区域。

- 每个模块提供 `modules/<name>.py`，定义 `build(add)`。逐件调用 `add(ref, mpn, manufacturer, lcsc, value, footprint, x, y, rotation, pins)`。
- `pins` 用字符串焊盘号作键，值为网络名。明确不连接的引脚填 `None`。完整列出所有电气焊盘，包括裸露散热焊盘 EP。
- 标准封装名使用 `Lib:Name`。自定义封装使用 `Custom:Name`，由对应模块提供 `libs/Custom.pretty/Name.kicad_mod`。
- 坐标单位为毫米，板左上角为原点，向右、向下为正。元件位于正面，旋转角单位为度。上行 USB-C 和 DC 靠 `y=0`，两个下行 USB-C 和两个 USB-A 靠 `y=80`，SD 卡座靠 `x=100`。
- 共用网络名为 `GND`、`VIN24`、`+5V`、`+3V3`、`+1V2`。两路 PD 输出各自独立。
