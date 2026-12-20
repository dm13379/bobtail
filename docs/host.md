# 电脑上游口

## 供电隔离与连接检测

J150 的 A4、A9、B4、B9 同接 `HOST_VBUS`。板上没有从任何供电轨向该网络供电的开关、上拉或电源连接。该网络只有三条支路。

| 支路 | 电路与作用 |
|---|---|
| 过压瞬态 | D153 用 [ESD5Z6.0T1G](https://www.onsemi.com/download/data-sheet/pdf/esd5z2.5t1-d.pdf) 对地钳位，1 脚为阴极。 |
| Type-C 检测 | R150 和 R151 串联到 U150 的 5 脚。680 kΩ 和 220 kΩ 各 ±1%，合计 891 至 909 kΩ，处于 TI 规定的 880 至 910 kΩ 范围内。 |
| 集线器检测 | R152、R153 以 22 kΩ 和 100 kΩ 分压。5 V 时标称输入约 4.10 V，电阻支路约 41 µA。[74LVC1G17](https://www.diodes.com/assets/Datasheets/74LVC1G17.pdf) 支持断电隔离与 5.5 V 输入，向 U1 输出 3.3 V 逻辑 `HOST_DET`。 |

U150 的 `PORT` 接地，默认仅作为受电端。CC 电阻由芯片提供，U150 由本板 `V5` 和 `V3V3` 供电。保持端口配置为 UFP。依据 [TI HD3SS3220 规格书](https://www.ti.com/lit/ds/symlink/hd3ss3220.pdf) §6.3.12，`ENn_CC` 直接接地时，启动必须保证 5 V 电源稳定至少 2 ms 后 3.3 V 电源才开始上升。样机上需用示波器确认，也需在外部电源通断时实测上游 VBUS 漏电流。

U150 使用 `PD_SCL`、`PD_SDA`，7 位地址 `0x47`。`HOST_ATT_N` 只提示状态变化。主控在启动和中断后读取寄存器 `0x09` 的 `ATTACHED_STATE[7:6]`。当值为二进制 `10` 时，拉低 `LED_HOST` 点亮 LED150。按规格书 §6.3.10 和 §6.6.3 清除中断。指示的是 Type-C 接入状态，USB 是否完成枚举需由系统另行观察。

## 数据链路

U1 的两对 SuperSpeed 信号直接连接 U150 公共端。按 TI §7.1 和图 7-3，发送端偏置需传到开关。C150 至 C153 各 100 nF，分别串在开关与插座之间的两组 TX 上。RX 由 U1 接收端提供偏置。D150 和 D151 保护两组 SuperSpeed 信号，D152 保护两根 CC 和两根 USB 2.0 数据线。三颗保护器的 1、2、4、5 脚都需用铜箔分别跨接至 10、9、7、6 脚，参见 [TI TPD4E05U06 表 4-2](https://www.ti.com/lit/ds/symlink/tpd4e05u06.pdf)。U150 的 0.4 mm 间距焊盘加宽至 0.25 mm，八个拐角焊盘缩短并向外偏置，投产前应与贴片厂核对钢网。

三只 Type-C 口共用 [Molex 1054500101](https://www.molex.com/en-us/products/part-detail/1054500101)，支持 24 触点和 5 A。封装采用 KiCad 10 的 `USB_C_Receptacle_Molex_105450-0101` 几何，管脚分配和正面禁布区见 [Molex SD-105450-001 第 2 页](https://www.molex.com/content/dam/molex/molex-dot-com/products/automated/en-us/salesdrawingpdf/105/105450/1054500101_sd.pdf)。要求装配时对四只接地镀槽焊接外壳，并核对伸入 PCB 的插脚可焊性。
