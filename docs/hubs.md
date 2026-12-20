# USB5744 级联与上电配置

| 芯片 | 上游 | 物理端口 1 | 物理端口 2 | 物理端口 3 | 物理端口 4 |
|---|---|---|---|---|---|
| U1 | HD3SS3220 | C1 | C2 | U2 | 禁用 |
| U2 | U1 | A1 | A2 | 禁用 | GL3224 |

两级都传输 USB 2.0 和 SuperSpeed。U1 端口 3 的 TX 连 U2 的 RX，反向信号由 U2 的 TX 送至 U1 的 RX。两方向各串联一对 100 nF 电容。USB-A 和读卡器同样在发送端隔直。USB-C 的隔直电容位于复用器与插座之间。两个空闲端口各将 D+ 和 D− 直接接至 V3V3，USB5744 在复位时禁用其两种速率的收发器。

## 供电和控制

- V1V2 的上升沿须早于或同步于 V3V3，RESET_N 和 VBUS_DET 不能早于 V3V3。每颗芯片用 10 kΩ 和 10 µF 生成复位延时，每个供电脚配 100 nF 旁路。满载四口双速工作时，数据表给出的单颗典型电流为 1.2 V 下 688 mA、3.3 V 下 93 mA。这些数值不代表保证上限。
- 25 MHz 晶体的额定负载为 12 pF。每端 18 pF 的初始值计入等效寄生 3 pF。样机应复测起振和频偏。
- U1 通过 HOST_DET 检测电脑 VBUS。U1 的 PRT_CTL3 直接驱动 U2 的 VBUS_DET。U2 的 PRT_CTL4 控制读卡器电源。PRT_CTL 上电时不可外加偏置。开通时控制器启用内部上拉，故障时开关可开漏拉低同一根线。C1_PWR 和 C2_PWR 送 MCU，启动时设为高阻。

## MCU 接口

1. U1 的 CFG_BC_EN 用 200 kΩ 下拉。U2 用 10 kΩ 下拉，使 A1、A2 在主机在线且开通端口时作为 BC1.2 CDP，主机离线时切换为 DCP。两颗芯片都采用独立端口控制。
2. U2_SDA 和 U2_SCL 各由 10 kΩ 上拉到 V3V3。每次复位后，U2 都在 7 位地址 `0x2D` 等待配置。MCU 完成配置后需发送 `AA 56 00` 以开始枚举并保持 SMBus 可用。**未运行该固件时，U2 不会自行枚举。**
3. 运行期通过 AN1903 的寄存器访问命令 `0x9937` 读取 `0x3100` 和 `0x3870`。两者的位 3 至 2 和位 5 至 4 分别对应 A1、A2。USB 2.0 的 L0 至 L2 与 SuperSpeed 的 U0 可用于识别连接。SuperSpeed 的 U2 省电态与未连接初值相同，不能仅凭该值判断拔出。过流状态读取 `0x0900` 和 `0x0902`。PRT_CTL 表示电源控制状态，不能用作设备连接指示。
4. 两颗芯片的 CFG_NON_REM 均用 200 kΩ 下拉。该绑带只能从物理端口 1 开始连续标为不可移除。若要求 USB 描述符准确反映板载设备，需按 AN1903 第 8 节的端口映射，在 U1 的 OTP 和 U2 的上电配置中分别标记级联节点与读卡器，同时更新 `USB2_NRD` 和 `USB3_NRD`，保留内部 HFC 设置。未编程时主机会把这两个端口也视为可移除。

## 设计依据

引脚、绑带、典型电流和焊盘尺寸取自 [USB5744 DS00001855M](https://ww1.microchip.com/downloads/aemDocuments/documents/UNG/ProductDocuments/DataSheets/USB5744-Data-Sheet-DS00001855.pdf) 第 3、8、10、11 节。板内互连、复位与 CDP 选项参照 [USB5744 Hardware Design Checklist](https://ww1.microchip.com/downloads/en/DeviceDoc/USB5744-Hardware-Design-Checklist-00002970A.pdf) 第 4、7、9 节。SMBus 命令和状态位见 [AN1903 修订 F](https://ww1.microchip.com/downloads/aemDocuments/documents/OTH/ApplicationNotes/ApplicationNotes/AN1903-Config-Options-for-USB5734-USB5744-USB5742.pdf)。PRT_CTL 偏置限制见 [Microchip 上电配置说明](https://support.microchip.com/s/article/Failure-To-Enumerate-USB57xx-with-PRTCTL-Pin-Strapping)。
