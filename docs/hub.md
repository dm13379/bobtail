# USB5744 级联与生产配置

两颗 [USB5744-I/2G](https://www.lcsc.com/product-detail/USB-ICs_Microchip-Tech-USB5744-I-2G_C633621.html) 共用上行带宽。各 SS 发射器每线串联 100 nF，接收器不重复串联。级联中一级 TX 接二级 RX，二级 TX 接一级 RX，D+ 和 D− 同极直连。内部 MCU 仅提供控制与状态接口，不承载外部设备的数据。

| 芯片 | 物理端口 | 设备 | 电源控制 | 数据 |
|---|---|---|---|---|
| U401 | 上行 | UP | UP_ATT 驱动 VBUS_DET | SS + USB2 |
| U401 | 1、2 | C1、C2 | 独立 UCPD Source 控制，PRT_CTL1/2 悬空 | SS + USB2 |
| U401 | 3 | U402 固定上行 | CAS_EN 驱动 U402 VBUS_DET | SS + USB2 |
| U401 | 4 | STM32 固定维护接口 | MCU_USB_EN 允许 MCU 拉起 D+ | USB FS |
| U402 | 1、2 | A1、A2 | A1_EN、A2_EN 分别共接开关 EN 和开漏 OC | SS + USB2 |
| U402 | 3 | GL3224 固定设备 | SD_EN | SS + USB2 |
| U402 | 4 | 禁用 | D+、D− 均接 +3V3，SS 及控制脚悬空 | 无 |

## 上电与出厂设置

依据 [DS00001855L](https://ww1.microchip.com/downloads/en/DeviceDoc/USB5744-Data-Sheet-DS00001855L.pdf) 表 3-1、3-12、3-13、10-7 和图 11-3，1.2 V 应先于或同时于 3.3 V 建立。每片 8 个核心和 4 个 I/O 供电脚各放 100 nF。SYS_PG 经 10 kΩ 和 10 µF 延迟两片复位释放，标称时间常数 100 ms。实测须覆盖电容偏压、短时掉电再上电、最短复位低电平 5 µs、复位前时钟稳定及释放后 1 ms 绑带保持。每片独立 25 MHz 晶体，按每端 3 pF 管脚及约 1 pF 走线寄生，(20 + 3 + 1)/2 = 12 pF。须实测频偏、起振及驱动功率。RBIAS 经 12 kΩ 1% 接地，ATEST 接地。EP 为 4.6 mm 方形，九个 0.20 mm 金属化孔，要求树脂填孔盖铜，板厂须确认此工艺及钢网窗口。未做封装实装验证。

两片均使用内部 ROM，38、39 脚悬空。U401 的 CFG_BC_EN 以 200 kΩ 下拉，U402 用 10 kΩ 下拉，分别禁用 BC 与仅启用 P1/P2。两片 CFG_NON_REM 均 200 kΩ 下拉。绑带无法单选 P3 为固定设备，生产时需用 Microchip Pro-Touch 对照 [AN1903E](https://ww1.microchip.com/downloads/en/AppNotes/00001903E.pdf) 配置两片 USB2_NRD (3009h) 和 USB3_NRD (44AAh)，U401 置位 3、4，U402 置位 3，保留其余非端口位。应先使用可逆配置核对双 Hub 的实际描述符和端口映射，再决定是否烧录 OTP。本交付未烧录。

[硬件检查表](https://ww1.microchip.com/downloads/en/DeviceDoc/USB5744-Hardware-Design-Checklist-00002970A.pdf) §4 要求仅接 USB2 的口关闭相应 SS 功能，但 AN1903E 注 3-8 要求 USB2/SS 的端口禁用值一致。U401 P4 的 SS 引脚悬空，不能直接同时禁用两侧，否则 MCU 消失。量产前需 Microchip 确认该硅版本允许的 USB2 独占配置。另需核对 Type-C 自主供电和主机端口电源请求、过流上报的一致性，U401 不直接控制 PD 开关。

## 充电与连接观察

按硬件检查表 §9.4，U402 看到 CAS_EN 高且主机已开启对应端口时为 CDP，可传输数据。CAS_EN 低时为 DCP，无数据。主机休眠若保持路径、端口电源和 VBUS 检测，目标是保持 CDP 供电并挂起传输；若撤销级联使能则切 DCP。若仅撤销某口供电且级联仍在，该口可能断电。须分别实测睡眠、唤醒和拔插。PRT_CTL 输出低关断，开启时内部弱上拉，故障开漏回拉。同一信号低电平不能单独区分主机关断和过流。

公开 AN1903E 提供 OCS 状态，没有找到可供外部 MCU 读取的每口实时连接位。主机服务应按物理拓扑定位 U402 的 USB2 和 SS 逻辑 Hub，读取物理口 1、2 的端口 GET_STATUS，逐口对两侧 wPortStatus 位 0 取逻辑或，经 MCU USB FS 发送给 STM32。插拔、恢复和拓扑变化时刷新。USB 维护链路失效、主机未运行服务、挂起或脱机时，MCU 清除陈旧状态，无法指示仅充电的设备。开关使能、负载电流或过流均不能证明连接。主机服务、MCU 固件和实物行为未验证。
