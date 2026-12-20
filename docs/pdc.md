# USB-C 下行口

两口独立供电，每口最高 45 W。以下以 J250 为例，J300 对应器件编号加 50。两颗 TCPP02-M18 共用 PD_SCL、PD_SDA。U250 的第 15 脚接地，地址为 0x34。U300 的第 15 脚接 3.3 V，地址为 0x35。均为七位地址。

## 电压与保护

TPS55289 的输出经 Q250、Q251 的背靠背 N 沟道 MOSFET 和 R250 的 10 mΩ 分流电阻到达插座。两个源极接在一起，关断时阻断双向电流。U250 用第 9、8 脚检测 R250 上的压差，第 6、7 脚驱动两只开关。按 [TCPP02 数据表](https://www.st.com/resource/en/datasheet/tcpp02-m18.pdf) 表 6 和表 12，典型过流点为 4.2 A。计入 35–45 mV 门限和电阻 ±1%，范围约 3.47–4.55 A。合同限流另由 [TPS55289 设置](power.md)。

按 [CSD17577Q3A 数据表](https://www.ti.com/lit/ds/symlink/csd17577q3a.pdf) 的 4.5 V 栅源电压、25 °C、每只 6.4 mΩ 上限估算，3 A 时上述开关与分流器合计压降约 69 mV，耗散约 0.21 W。此值不含变换器侧分流器、PCB、插座与温升。调压依据插座侧采样，R254 和 R255 按 100 kΩ 与 15 kΩ 分压。20 V 对应 ADC 输入约 2.61 V。

上电后使能 TCPP02 并置于正常工作模式，保持 GDP 关闭，等待 C1_PWR 允许、CC 检测到设备且输出达到初始电压后才开启 GDP。断开或硬复位时先关 GDP，再经 I²C 开启 VBUSD。保持 U250 使能，监视 C1_SENSE，达到安全电压后关闭放电。C253 在插座侧并联 4.7 µF，D252 吸收瞬变。数据表第 7.8 节的 10 µF 负载放电时间小于 220 ms。样板须测实际负载和线缆下的时间，并核对 TVS 动态钳位与负载甩脱过冲。

## 数据与指示灯

USB 2.0 的两组同名引脚相连。U251 的 OEn 接地，A0 为集线器发送，A1 为接收。[HD3SS3212 图 7](https://www.ti.com/lit/ds/symlink/hd3ss3212.pdf) 所示的 100 nF 交流耦合放在复用器至插座的两组 TX 上。每对数据线使用一只 [TPD2EUSB30A](https://www.ti.com/lit/ds/symlink/tpd2eusb30.pdf)。

| 有效 CC | C1_SEL | 高速通道 | 另一脚检测到 Ra 时允许的唯一供电信号 |
|---|---|---|---|
| CC1 | 高 | C0/C1 对应 TX1/RX1 | C1_VCONN2 |
| CC2 | 低 | B0/B1 对应 TX2/RX2 | C1_VCONN1 |

D250 绿色灯由 LED_C1 拉低点亮，表示已连接。D251 琥珀灯由 LED_PD1 拉低点亮，仅表示有效的显式 PD 合同。软件须依据 CC、合同及故障状态控制指示灯。

## VCONN

[USB Type-C 2.4 表 4-4](https://e2e.ti.com/cfs-file/__key/communityserver-discussions-components-files/196/USB-Type_2D00_C-Spec-R2.4-_2D00_-October-2024.pdf#page=154) 要求单通道 SuperSpeed 源端支持 1 W。TCPP02 的内部 VCONN 开关仅支持 40 mA。固件必须禁用其 V1、V2 和 VCONND 位。U252/U253 从 5 V 供电，分别通过 D260/D261 向未用于通信的 CC 脚供电。[ES1GL](https://www.lcsc.com/product-detail/C2923902.html) 反向阻断 CC 向 5 V 倒灌。C264/C265 每路 330 pF，另有 TCPP02、模拟开关、整流器、引脚与走线电容。按 [ST AN5225](https://www.st.com/resource/en/application_note/an5225-usb-typec-and-power-delivery-technology-stmicroelectronics.pdf) 核对接收端总电容 200–600 pF。

- [TPS2553](https://www.ti.com/lit/ds/symlink/tps2553.pdf) 的 49.9 kΩ 档规定限流 475–565 mA。1 W 在 3 V 下需 333 mA，加两支 1 kΩ 负载约 344 mA。以整流器在 1 A 时的 1.25 V 压降估算，334 mA 时耗散约 0.42 W。两口同时满载时须测整流器温升及最低 VCONN 电压。U252、U253 与 U250 的开漏故障输出共用 C1_OC_N。
- [TMUX1136](https://www.ti.com/lit/ds/symlink/tmux1136.pdf) 使用 5 V 供电。复位时两路使能均有下拉，选择 B 端连接 UCPD。使能某一路时，该通道切到 A 端，隔离 MCU 并接入 1 kΩ 放电电阻。功率电流不经过 U250、U254。
- 撤销使能后 D262/D263 反偏。1 MΩ 与 10 nF 形成 10 ms 标称时间常数，延迟切回 CC 通信端。以 2.7 V 起始电压计算，约 5.9 ms 后降到 1.49 V，约 11.3 ms 后降到 0.87 V。保持 TCPP02 正常工作，预留 20 ms 再检测重新连接。相反方向的 VCONN 使能始终为低。

以上为设计值和数据表计算。样板须用示波器检查接通前隔离、关断余压、复位、短接 VBUS、CC 电容与双向插拔，尤其应实测不同温度下的二极管漏电、RC 容差和切换时序。尚无波形、眼图、热测试或 USB-IF 认证结果。
