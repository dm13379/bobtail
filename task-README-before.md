# 模块交接约定

执行用户的 AGENTS.md，按 TASK.MD 验收，任务顺序见 PLAN.md。各模块只编辑自己负责的文件。先向集成人确认跨模块网络名、位号范围和布局区域。

- 每个模块提供 `modules/<name>.py`，定义 `build(add)`。逐件调用 `add(ref, mpn, manufacturer, lcsc, value, footprint, x, y, rotation, pins)`。
- `pins` 用字符串焊盘号作键，值为网络名。明确不连接的引脚填 `None`。完整列出所有电气焊盘，包括裸露散热焊盘 EP。
- 标准封装名使用 `Lib:Name`。自定义封装使用 `Custom:Name`，由对应模块提供 `libs/Custom.pretty/Name.kicad_mod`。
- 坐标单位为毫米，板左上角为原点，向右、向下为正。元件位于正面，旋转角单位为度。上行 USB-C 和 DC 靠 `y=0`，两个下行 USB-C 和两个 USB-A 靠 `y=80`，SD 卡座靠 `x=100`。
- 共用网络名为 `GND`、`VIN24`、`+5V`、`+3V3`、`+1V2`。两路 PD 输出各自独立。
- 模块全局变量 `PIN_INFO` 记录引脚名称和 KiCad 电气类型，例如 `{'U1': {'1': ('VCC', 'power_in'), '2': ('SDA', 'bidirectional')}}`。IC 必须提供，其他元件按需提供。同一 MPN 复用首个器件的映射。

## 网络接口

- 一级 Hub 接 `UP`、`C1`、`C2`、`CAS`，二级 Hub 通过 `CAS` 级联，接 `A1`、`A2`、`SD`。各链路使用后缀 `_TX_P`、`_TX_N`、`_RX_P`、`_RX_N`、`_D_P`、`_D_N`。TX 和 RX 以 Hub 端为准，级联以一级 Hub 为准。hub 负责所有 Hub TX 耦合及级联，其他模块负责自身芯片 TX 耦合。
- up 在模块内检测并分压 `HOST_VBUS`，输出 `UP_ATT`（3.3 V 高有效）给一级 Hub 和 mcu。一级 Hub 通过 `CAS_EN` 驱动二级 Hub 的 VBUS 检测，端口 4 通过 `MCU_D_P`、`MCU_D_N` 和 `MCU_USB_EN` 提供主机与 MCU 之间的 USB FS 维护接口。
- 二级 Hub 输出读卡器使能 `SD_EN`。每个 A 口的使能和开漏过流反馈共用 `A1_EN` 或 `A2_EN`，mcu 监听这两路。实际连接状态由主机查询后通过维护接口上报，详见 docs/mcu.md。
- mcu 负责所有 LED 和共用 `I2C_SCL`、`I2C_SDA` 的上拉。两路 PD 分别使用前缀 `PD1_`、`PD2_`。MCU 侧使用 `CC1`、`CC2`、`EN`、`VBUS_EN`、`SW`、`VBUS_ADC`、`FAULT_N`、`SEL` 后缀。pd 负责默认偏置，SEL 接方向切换器，VBUS_EN 使能保护芯片，SW 控制供电路径。TCA6408A 通过 `VCONN1`、`VCONN2` 和 `BLEED1`、`BLEED2` 控制 VCONN 供电与放电，复位共用 `MCU_NRST`。pd 与 ports 通过 `VBUS`、`CC1C`、`CC2C` 后缀对应的端口侧网络连接。
- power 输出 `VIN24`、`+5V`、`+3V3`、`+1V2`、`SYS_PG`。

## 区域与位号

| 模块 | x（mm） | y（mm） | 起始位号数字 |
|---|---|---|---|
| power | 0–35 | 0–27 | 100 |
| up | 35–68，UP 中心 49 | 0–17 | 200 |
| mcu | 68–100，另含端口 LED | 0–25 | 300 |
| hub | 35–72 | 18–60 | 400 |
| sd | 72–100 | 26–60 | 500 |
| pd | 0–35 | 28–65 | 600 |
| ports | C1、C2、A1、A2 中心依次为 15、35、59、82 | 65–80 | 800 |
