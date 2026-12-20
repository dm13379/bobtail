# 双路 PD 控制与状态接口

U301 采用 [STM32G0B1CBT6，DS13560 表 12 的 LQFP48 GP 列](https://www.st.com/resource/en/datasheet/stm32g0b1ve.pdf)。两套 CC 引脚能同时使用，USB FS 和 SWD 各占独立引脚。下表规定固件接口，未实现或验证固件。

|脚|端口|网络或功能|脚|端口|网络或功能|
|---:|---|---|---:|---|---|
|1|PC13|SYS_PG 输入|25|PB13|LED_C2_N|
|2|PC14|UP_ATT 输入|26|PB14|LED_PD2_N|
|3|PC15|MCU_USB_EN 输入|27|PB15|PD1_CC2|
|4|VBAT|+3V3|28|PA8|PD1_CC1|
|5|VREF+|+3V3|29|PA9|DB1_CC1 下拉|
|6|VDD/VDDA|+3V3|30|PC6|LED_A1_N|
|7|VSS/VSSA|GND|31|PC7|LED_A2_N|
|8|PF0|A1_EN 输入|32|PA10|DB1_CC2 下拉|
|9|PF1|A2_EN 输入|33|PA11|MCU_D_N|
|10|PF2|MCU_NRST|34|PA12|MCU_D_P|
|11|PA0|PD1_VBUS_ADC，IN0|35|PA13|SWDIO|
|12|PA1|PD2_VBUS_ADC，IN1|36|PA14|SWCLK/BOOT0|
|13|PA2|NC|37|PA15|PD1_SW|
|14|PA3|NC|38|PD0|PD2_CC1|
|15|PA4|PD1_VBUS_EN|39|PD1|DB2_CC1 下拉|
|16|PA5|PD2_VBUS_EN|40|PD2|PD2_CC2|
|17|PA6|LED_UP_N|41|PD3|DB2_CC2 下拉|
|18|PA7|NC|42|PB3|LED_POWER_N|
|19|PB0|PD1_SEL|43|PB4|LED_FAULT_N|
|20|PB1|PD2_SEL|44|PB5|PD2_SW|
|21|PB2|PD1_FAULT_N 输入|45|PB6|I2C1 SCL|
|22|PB10|PD2_FAULT_N 输入|46|PB7|I2C1 SDA|
|23|PB11|LED_C1_N|47|PB8|PD1_EN|
|24|PB12|LED_PD1_N|48|PB9|PD2_EN|

## 上电与调试

用内部 HSI16 和 PLL 提供系统时钟，USB FS 使用 HSI48 和 CRS 的 SOF 校准。禁用 HSE、LSE 以释放 PF0/1、PC14/15。J301 为 1.27 mm 双排 SWD，1 为目标电压参考，2 为 SWDIO，3、5、9 接地，4 为 SWCLK，10 为低有效复位，6、7、8 悬空。排针有第 7 针，配无堵孔插头。禁止调试器从 VTref 供电。保留 SWD，按选项字节选择用户 Flash 启动，保持 PF2 为 NRST。

复位期间普通 GPIO 高阻，外部下拉关闭各路 EN、VBUS_EN、SW，SEL 默认低。R301/302 把 I²C 拉至 3.3 V，R303 上拉复位，灯默认灭。按 [AN5225 §11.3.1](https://www.st.com/resource/en/application_note/an5225-introduction-to-usb-typec-power-delivery-for-stm32-mcus-and-mpus-stmicroelectronics.pdf)，R304–307 把 DBCC 分别下拉至地，不与 CC 相连。软件禁止两路 dead battery 功能。空片可能进入 [AN2606 第 50 章](https://www.st.com/resource/en/application_note/an2606-.pdf) 所列 ROM 引导程序，PA9、PD1 可能成为输出，因此不用硬短接。ROM 可能使用 LED、CC 和 USB 引脚，此时灯态无效。EN、SW 避开 ROM 发送脚，PA4/5 为 ROM SPI1 片选与时钟输入。空片不提供 PD 服务。样机应在空片、复位、烧录及欠压状态测两路 VBUS，确认均无误供电。

## 端口控制

I²C 先以 100 kHz 启动。2.2 kΩ 上拉按 30%–70% 上升 1 µs 估算允许约 536 pF，实际仍受总线器件和标准电容上限约束。上板测上升沿。两套独立状态机共用总线，使用七位地址。端口 1、2 的 TPS55289 为 0x74、0x75，[TCPP02-M18](https://www.st.com/resource/en/datasheet/tcpp02-m18.pdf) 为 0x34、0x35。TCA6408A 使用 0x20，与 MCU 共用 MCU_NRST。P0–P3 依次控制 PD1、PD2 各自 CC1、CC2 的 VCONN 供电，P4–P7 同序控制放电，均高有效。禁止同一路同时供电和放电。

1. 先保持 SW、EN 为低，确认 SYS_PG。把 VCONN 选择输出锁存清零后再设为输出。置 VBUS_EN 有效以启动保护芯片，配置保护和放电。确认无故障、VBUS 安全后才在两根 CC 上宣告源端 Rp。
2. 检出稳定 Rd 后按方向设置 SEL，CC1 为低、CC2 为高。仅在需要时向非通信侧提供 VCONN。使能 EN，按默认 5 V 初始化转换器并确认设定，闭合供电路径 SW。ADC 在端口侧复核，68 kΩ / 10 kΩ 分压对应 VBUS = ADC码 × VREF / 4095 × 7.8，20 V 对应约 2.56 V。按分压和滤波时间选采样间隔并校准参考。
3. 每路独立宣告 5 V/3 A、9 V/3 A、15 V/3 A、20 V/2.25 A。接收有效请求后调压，待实测进入目标范围才发 PS_RDY。FAULT_N 低、撤销连接或失电时断开对应 SW，停转换器，关闭 VCONN 并执行放电，复核 VBUS 后才能重启。硬件保护必须独立于 I²C 响应。

## 指示灯和主机接口

各 LED 由 GPIO 灌电流，低有效。470 Ω 在正向压降 2.0 V 时约 2.8 mA，3.0 V 时约 0.64 mA。需检查蓝绿灯亮度。D301 跟随 SYS_PG 和初始化自检，D302 汇总电源异常、保护报警、通信错误及 A 口异常掉电。A1_EN、A2_EN 是使能和过流复用信号，单独低电平不能区分禁用和故障，主机可同时上报 Hub 过流状态。

D303 要求 UP_ATT 有效且 HD3SS3220 地址 0x47 的寄存器 0x09 位 7:6 为 10。D304、D306 取对应 UCPD 的 Attached.SRC 状态。D305、D307 取对应策略引擎的显式合约标志，默认供电不亮，协商到 5 V 仍亮，硬复位、合约失效或分离时熄灭。

D308、D309 依赖主机配合。MCU_USB_EN 有效时 MCU 作为一级 Hub 端口 4 的内部 USB FS 设备附着。主机按拓扑找到同一集线器下的二级 USB 2.0 与 SuperSpeed Hub，分别查询物理口 1、2 的 GET_STATUS，逐口对两个 wPortStatus 的连接位取或。通过厂商自定义 HID Output Report 发送一字节，位 0、1 表示 A1、A2 已连接，位 2、3 表示对应过流，其他位清零。主机每秒刷新一次并在状态变化时更新。设备收到新报告才点亮，超过三秒未更新、主机断开、挂起、USB 复位或 MCU_USB_EN 无效时清除连接状态。主机代理和固件均需另行开发，离线充电无法显示 A 口连接。不得以负载电流或使能电平代替设备连接。
