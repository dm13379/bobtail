# 主控、调试和端口状态

U550 采用 STM32G0B1CBT6 的 LQFP48 通用供电版本。引脚分配依据 [DS13560](https://www.st.com/resource/en/datasheet/stm32g0b1cb.pdf) 和 [ST 官方引脚数据](https://github.com/STMicroelectronics/STM32_open_pin_data/blob/master/mcu/STM32G0B1C%28B-C-E%29Tx.xml)。封装采用 KiCad 10 的 `LQFP-48_7x7mm_P0.5mm` 焊盘尺寸，板背安装。

| 功能 | 端口 C1 | 端口 C2 |
|---|---|---|
| CC1、CC2 | UCPD2，PD0、PD2，38、40 脚 | UCPD1，PA8、PB15，28、27 脚 |
| VBUS 电压反馈 | PB1，ADC IN9，20 脚 | PB0，ADC IN8，19 脚 |
| TPS55289 使能、故障 | PB4、PB5，43、44 脚 | PA5、PA4，16、15 脚 |
| TCPP02 使能、告警 | PB3、PC7，42、31 脚 | PB11、PB2，23、21 脚 |
| HD3SS3212 方向选择 | PA15，37 脚 | PB12，24 脚 |
| USB5744 端口控制 | PC14，2 脚 | PC15，3 脚 |
| CC1、CC2 外部 VCONN 使能 | PC6、PB8，30、47 脚 | PB10、PB9，22、48 脚 |
| 连接灯、合同灯 | PA11、PA12，33、34 脚 | PB13、PB14，25、26 脚 |

| 共用功能 | 主控引脚与设置 |
|---|---|
| PD 与上游 I²C | I2C1，PB6/PB7，45/46 脚，AF6 开漏，SCL/SDA 各有 2.2 kΩ 上拉到 3.3 V |
| 下级集线器 SMBus | I2C2，PA7/PA6，18/17 脚，AF8 开漏，SCL/SDA 由集线器模块上拉 |
| 主机口中断、连接灯 | PC13，1 脚，低有效输入。PF0，8 脚，低有效输出 |
| A1/A2 负载电流 | PA1/PA0，12/11 脚，ADC IN1/IN0 |
| A1/A2 连接灯 | PA3/PA2，14/13 脚，低有效输出 |
| 故障灯 D550 | PF1，9 脚，低有效。R554 限流，红灯 |
| 调试 | PA13/PA14，35/36 脚，SWDIO/SWCLK。PF2，10 脚，NRST |

**J550** 是 2.54 mm 单排 5 针直插排针。从方焊盘起按 1 至 5 脚依次接 VTref、SWDIO、GND、SWCLK、NRST。用板上 24 V 输入供电，探针只读 3.3 V 参考。R551 将 SWCLK/BOOT0 弱下拉，R550 和 C554 给复位线提供上拉与滤波。

**供电与上电状态** 按 [AN5096](https://www.st.com/resource/en/application_note/an5096-getting-started-with-stm32g0-series-hardware-development-stmicroelectronics.pdf) 将 VBAT、VREF+、VDD 并接 3.3 V。C550/C551 为 100 nF 和 4.7 µF，C552/C553 为 100 nF 和 1 µF。使用内部 HSI16 时钟与 PLL，PF0、PF1 留作灯控。两个 C 口均为电源提供方，按 [ST 的 DBCC 配置说明](https://community.st.com/stm32-mcus-60/faq-using-dead-battery-pins-in-an-stm32-with-an-integrated-ucpd-136279) 将 PA9、PA10、PD1、PD3 接地。禁用这四脚的数字输出及对应外设复用功能。初始化时触发 SYSCFG_CFGR1 的 UCPDx_STROBE 位，禁用 CC 死电池下拉。

**固件接口约定** 仅描述硬件行为与使用条件，本设计不含固件。

- 复位时各路变换器及保护开关的使能端由外部下拉关断。C1_PWR 与 C2_PWR 连接 USB5744 的双向控制口。PC14、PC15 禁用 LSE，上电及正常读取时保持高阻且禁用上下拉，报告过流时才可低速开漏拉低，禁止推挽输出。TPS55289、TCPP02 和上游 HD3SS3220 共用 I2C1。先检查器件应答，再启用相应电源，保持 PHY 方向与 CC 检测一致。
- [TCPP02-M18 表 8](https://www.st.com/resource/en/datasheet/tcpp02-m18.pdf) 给出内部 VCONN 开关最大工作电流 40 mA。外部 VCONN 电路按每口 1 W 设计，内部 V1、V2 开关保持关闭。各口独立使用两根高有效控制线，未连接、切换方向或故障时均拉低。确认需要线缆供电后，若 CC1 用于通信则仅使能 VCONN2，若 CC2 用于通信则仅使能 VCONN1，禁止同时使能两路。
- 每口独立检测 CC 连接、设置 Rp、切换方向、控制 VCONN 及 VBUS，依据合同改变输出。仅在有效显式 PD 合同成立后点亮对应合同灯。失连或硬复位时熄灭合同灯并按 PD 时序处置 VBUS。电压反馈按各端口分压比还原，ADC 采样时间需适应分压电阻的源阻抗。
- 主机连接灯读取 HD3SS3220 的接入状态，不能用 VBUS 检测代替。USB-A 连接灯结合 U2 的 USB 2.0 和 SuperSpeed 端口状态以及各路电流检测，先校准空载偏置，再对采样结果消抖。省电态下保留有效的连接历史。无数据交换且电流低于检测分辨率的设备可能无法识别，插座未配机械在位触点。
- D550 由主控汇总报告 TPS55289 和 TCPP02 的低有效故障或告警。保护器件在硬件中执行自身保护动作。空白主控不会协商 PD 或驱动状态灯。
