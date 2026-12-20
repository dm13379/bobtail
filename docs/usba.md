# USB-A 下行端口

| 接口 | 电源开关 | 限流电阻 | 分流器 / 放大器 | 连接灯 |
|---|---|---|---|---|
| A1 · J200 | U200 | R200 | R202 / U202 | LED200 |
| A2 · J201 | U201 | R201 | R203 / U203 | LED201 |

## 数据和充电

两个 [XKB U231-091N-3BLRC11](https://www.helloxkb.com/index.php/Home/Goods/goodsInfo/id/283.html) 均为额定 3 A 的 USB 3.0 母座，采用 JLCPCB C2880594 的 9 个通孔接点和 4 个屏蔽焊脚槽。D−、D+ 分别接 2、3 脚，SSRX−、SSRX+ 接 5、6 脚，SSTX−、SSTX+ 接 8、9 脚。1 脚是独立受控的 VBUS，4、7 脚和外壳接地。每对数据线使用一颗 [TPD2EUSB30A](https://www.ti.com/lit/ds/symlink/tpd2eusb30a.pdf) 并联保护，两条通道等效。D206、D207 保护各自的 VBUS。

USB5744 的 D± 直连母座，数据模式下须在对应下行端口启用 **BC1.2 CDP**。TX 交流耦合电容位于集线器侧。按 [Microchip 硬件检查表第 5.2 节、图 5-4](https://ww1.microchip.com/downloads/en/DeviceDoc/USB5744-Hardware-Design-Checklist-00002970A.pdf)，每条 `A*_PWR` 同时连接高有效 EN 和低有效开漏 FAULT，PRT_CTL 使用集线器内部上拉。外部不加偏置或 RC 延时。

## 每口 1.5 A 时的预算

- [TPS2557 数据表第 7.5 节](https://www.ti.com/lit/ds/symlink/tps2557.pdf) 给出 61.9 kΩ 的限流点 1.59–1.96 A，典型 1.785 A。正常负载加 1 kΩ 泄放电阻约为 1.505 A。关断后 220 µF 和 1 kΩ 的标称时间常数是 220 ms。泄放电阻接在分流器之前。
- 热态开关上限 35 mΩ，取样电阻上限 10.1 mΩ，二者的满载压降合计约 68 mV，另需计入配电线、过孔和回流压降。断电时 TI 给出的反漏上限是 1 µA，条件为输入 0 V、输出 6.5 V、结温 25 °C。打开的开关允许反向电流，A 口只用于连接受电外设。
- [INA190A4](https://www.ti.com/lit/ds/symlink/ina190.pdf) 以 3.3 V 供电。10 mΩ × 200 V/V 得出每安培 2 V，`A1_SENSE`、`A2_SENSE` 在 1.5 A 时各输出约 3 V。此信号供 MCU 辅助判定有负载的未枚举设备。空载时需校零，插拔时需滤除输出电容的充电电流。挂起、低电流和空插线的状态不能仅由电流区分。MCU 控制 `LED_A1`、`LED_A2`，低电平点亮。

## 核查范围

`bun tools/placement.ts usba` 检查了 34 个元件和 118 个焊盘，未发现位置或尺寸问题。前沿设计外伸 0.6 mm。上述电流与压降数据来自规格和计算。样板需在两口同时负载及 PD 满载时测量母座电压、CDP 握手、过流上报、插拔灯态及掉电反漏。
