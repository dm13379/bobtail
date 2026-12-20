# 实脚连通检查

输入为 `build/parts.json` 中的 382 个器件、281 个有名网络。重新运行 `bun run parts` 后执行 `python tools/electrical.py`。脚本以实物引脚号和无源器件两端查找连接。

**以下静态检查通过。**

## 实脚与独立网络

查找异网重号和只接到同一器件的命名网络。未命名的空脚只检查下列功能涉及的端子。

## USB 2.0 与 SuperSpeed

表内引脚顺序为正、负。每个 USB-C 口均检查 CC 两种方向和两排 D+/D−，每条发送通道检查一对隔直电容。USB 2.0 禁止交换极性。SuperSpeed 反相段共 11 处，须通过链路训练和正反插验证。

| 链路 | 端点一 | 串联元件 | 端点二 | 极性 |
|---|---|---|---|---|
| 级联 D | U1 17/18 | 直连 | U2 45/46 | 同向 |
| 级联 U1 TX | U1 19/20 | C18、C19 | U2 50/51 | 反相 |
| 级联 U2 TX | U2 47/48 | C61、C65 | U1 22/23 | 反相 |
| 读卡器 D | U2 24/25 | 直连 | U100 32/31 | 同向 |
| 读卡器 RX | U2 26/27 | C60、C64 | U100 5/4 | 同向 |
| 读卡器 TX | U100 2/1 | C101、C100 | U2 29/30 | 同向 |
| 主机 D | U1 45/46 | 直连 | J150 A6/A7 | 同向 |
| 主机 公共 TX | U1 47/48 | 直连 | U150 6/7 | 反相 |
| 主机 公共 RX | U1 50/51 | 直连 | U150 9/10 | 同向 |
| 主机 TX1 | U150 17/16 | C151、C150 | J150 A2/A3 | 反相 |
| 主机 TX2 | U150 21/20 | C152、C153 | J150 B2/B3 | 同向 |
| 主机 RX1 | U150 15/14 | 直连 | J150 B11/B10 | 同向 |
| 主机 RX2 | U150 19/18 | 直连 | J150 A11/A10 | 同向 |
| C1 D | U1 1/2 | 直连 | J250 A6/A7 | 同向 |
| C1 公共 TX | U1 3/4 | 直连 | U251 3/4 | 反相 |
| C1 公共 RX | U1 6/7 | 直连 | U251 7/8 | 同向 |
| C1 TX1 | U251 15/14 | C256、C255 | J250 A2/A3 | 反相 |
| C1 TX2 | U251 19/18 | C258、C257 | J250 B2/B3 | 同向 |
| C1 RX1 | U251 13/12 | 直连 | J250 B11/B10 | 反相 |
| C1 RX2 | U251 17/16 | 直连 | J250 A11/A10 | 同向 |
| C2 D | U1 8/9 | 直连 | J300 A6/A7 | 同向 |
| C2 公共 TX | U1 10/11 | 直连 | U301 3/4 | 反相 |
| C2 公共 RX | U1 13/14 | 直连 | U301 7/8 | 反相 |
| C2 TX1 | U301 15/14 | C306、C305 | J300 A2/A3 | 反相 |
| C2 TX2 | U301 19/18 | C308、C307 | J300 B2/B3 | 同向 |
| C2 RX1 | U301 13/12 | 直连 | J300 B11/B10 | 反相 |
| C2 RX2 | U301 17/16 | 直连 | J300 A11/A10 | 同向 |
| A1 D | U2 1/2 | 直连 | J200 3/2 | 同向 |
| A1 TX | U2 3/4 | C58、C62 | J200 9/8 | 同向 |
| A1 RX | U2 6/7 | 直连 | J200 6/5 | 同向 |
| A2 D | U2 8/9 | 直连 | J201 3/2 | 同向 |
| A2 TX | U2 10/11 | C59、C63 | J201 9/8 | 同向 |
| A2 RX | U2 13/14 | 直连 | J201 6/5 | 同向 |

## 集线器、读卡器与 SWD

U1.P3 控制 U2 的 VBUS 检测。U2.P1/P2 选 BC1.2，U2.P4 控制读卡器。核对了卡座四位数据、时钟、命令、卡检测、写保护和 SPI Flash。J550 顺序为 VTref、SWDIO、GND、SWCLK、NRST。

## 主机 VBUS 隔离

主机端 D150、D151、D152 采用直通布线。按 [TI 表 4-2](https://www.ti.com/lit/ds/symlink/tpd4e05u06.pdf)，1/10、2/9、4/7、5/6 各对焊盘应在板上同网。封装内部不提供跨接。 J150 四个 VBUS 触点只接 D153 阴极、U150.5 的 900 kΩ 检测支路和 U151.2 的 22/100 kΩ 分压支路。U150.4 接地选 UFP。这里只判断电阻网络和触点的静态路径，未测有源器件漏电、异常状态或插拔瞬态。

## USB-A 供电与负载检测

A1 经 U200 和 10 mΩ 分流器到 J200。U202 在 1.5 A 时理想输出 3 V。 A2 经 U201 和 10 mΩ 分流器到 J201。U203 在 1.5 A 时理想输出 3 V。

## PD 供电与控制

J250 对应 U350、U250、U251 和 U254。核对了双向阻断开关的共源接法、检测分压、CC 方向及 VCONN 两路开关和放电。 J300 对应 U400、U300、U301 和 U304。核对了双向阻断开关的共源接法、检测分压、CC 方向及 VCONN 两路开关和放电。 CC 电容检查仅计外置电容及 TCPP02 正常模式下的 40 至 100 pF。二极管、模拟开关、主控和走线还会增加电容，需量测总值及 PD 波形。

## 输入保护与稳压

U451 经电感至 V5，按 0.8 V 基准和 90.9/16.9 kΩ 分压估算 5.1030 V。 U452 经电感至 V1V2，按 0.8 V 基准和 49.9/91 kΩ 分压估算 1.2387 V。 U453 经电感至 V3V3，按 0.8 V 基准和 75/24 kΩ 分压估算 3.3000 V。 USB5744 的 VDD12 工作范围为 1.08 至 1.32 V。需在芯片焊盘复核含走线压降与纹波的端电压。

## 状态灯

LED450 电源（V5）、D550 故障（U550.9）、LED150 主机（U550.8）、LED200 A1（U550.14）、LED201 A2（U550.13）、D250 C1（U550.33）、D251 C1 合同（U550.34）、D300 C2（U550.25）、D301 C2 合同（U550.26）。

## 范围和依据

上述结果限于逻辑网络和标称参数。未测 PCB 连通、阻抗、信号完整性、热性能、负载阶跃或上电时序。未执行 USB 枚举、BC1.2、PD 协商、VCONN 或放电测试。连接及合同指示依赖另行提供的固件。

物理引脚依据 [USB5744](https://ww1.microchip.com/downloads/en/DeviceDoc/USB5744-Data-Sheet-DS00001855G.pdf)、[USB5744 设计检查表](https://ww1.microchip.com/downloads/en/DeviceDoc/USB5744-Hardware-Design-Checklist-00002970A.pdf)、[GL3224 图 3.2](https://datasheet.lcsc.com/datasheet/pdf/5c4f88684f5251afc47f0c71b7afbb47.pdf?productCode=C157357)、[HD3SS3220](https://www.ti.com/lit/ds/symlink/hd3ss3220.pdf)、[HD3SS3212](https://www.ti.com/lit/ds/symlink/hd3ss3212.pdf)、[STM32G0B1](https://www.st.com/resource/en/datasheet/stm32g0b1cb.pdf) 和 [TCPP02-M18](https://www.st.com/resource/en/datasheet/tcpp02-m18.pdf)。CC 容量参考 [ST 的接收端说明](https://community.st.com/stm32-mcus-products-25/unable-to-sink-5v-over-usb-pd-148641)。

电源依据 [TPS55289](https://www.ti.com/lit/ds/symlink/tps55289.pdf)、[TPS2557](https://www.ti.com/lit/ds/symlink/tps2557.pdf)、[INA190](https://www.ti.com/lit/ds/symlink/ina190.pdf)、[LMR51450](https://www.ti.com/lit/ds/symlink/lmr51450.pdf) 和 [TPS2663](https://www.ti.com/lit/ds/symlink/tps2663.pdf)。
