# 下行连接器、电源与数据

## USB-C

J800、J801 使用 [Molex 1054500101](https://www.lcsc.com/product-detail/C134092.html)。四个 VBUS 焊盘接各自的 PD 电源，A5、B5 接对应端口保护器的 CC1C、CC2C。A6/B6 并为 D+，A7/B7 并为 D−，SBU 悬空。壳体与 GND 直接连接。接口中心距为 20 mm，连接器前缘对齐板边。

U800、U801 按 [TI HD3SS3212 SLASE74F 第 6 节、图 5 及 RKS0020A 图纸](https://www.ti.com/lit/ds/symlink/hd3ss3212.pdf) 连接。A0 收、A1 发，收发方向以 Hub 为准。OEn 接地使能，两个保留脚悬空，EP 接地。Hub TX 侧串联交流耦合电容，MUX 到插座之间不重复串接。打样时需检查接收端偏置和两种方向的眼图。

|有效 CC|SEL|MUX 端|插座 TX+ / TX−|插座 RX+ / RX−|
|---|---|---|---|---|
|CC1|0|B|A2 / A3|B11 / B10|
|CC2|1|C|B2 / B3|A11 / A10|

复位时 SEL 下拉选 B，PD 电路保持 VBUS 和 VCONN 关闭。D816、D817 为 [24 V 双向 ESD 管](https://www.lcsc.com/product-detail/C69324.html)，仅承担静电泄放。其脉冲钳位可能超过电源器件耐压，持续过压由 PD 电源路径保护。需联合验证浪涌残压。

## USB-A

J802、J803 使用 [Würth 692122030100](https://www.we-online.com/en/components/icref/nxp/LS1028ARDB-PA-Other)，额定 1.8 A，中心距 23 mm，按封装前缘超出板边约 2.3 mm 放置。该型号未核实嘉立创料号，需外采并确认外壳开孔。每口 VBUS 配置 [150 µF、6.3 V 聚合物电容](https://industrial.panasonic.com/sa/products/pt/poscap/models/6TPE150MAZB) 和 [5.5 V ESD 管](https://www.ti.com/lit/ds/symlink/tpd1e10b06.pdf)。四口全部 USB 2.0 和 SuperSpeed 线对分别使用 [TPD2EUSB30](https://www.ti.com/lit/ds/symlink/tpd2eusb30.pdf) 双通道保护，布局需保证泄放路径短并避免支线。

U802、U803 各用一颗 [TPS2553DBVR，SLVS841G 表 5-1、第 6 节及式 1–3](https://www.ti.com/lit/ds/symlink/tps2553.pdf)。每口 EN 与开漏 FAULT 接同一条 USB5744 PRT_CTL 线。复位由 Hub 下拉关断，正常时由 Hub 开启。MCU 只读电平，不能仅凭低电平区分主机关断与故障，也不能把使能当成设备连接。

R800、R801 均为 15.4 kΩ ±1%。代入限流公式，最小值为 25230/15.554^1.016 = 1552 mA，标称 1656 mA，最大 1775 mA。开关额定连续 1.5 A。1.5 A 时典型 85 mΩ 产生 128 mV 压降、0.191 W 损耗，按全温最大 135 mΩ 则为 203 mV、0.304 W。按 5.136 V 标称母线和 4.75 V 口端下限计算，最坏开关压降后还剩 183 mV，须再扣除稳压误差、铜箔与接点压降。需双口同时加载、短路并检查温升与恢复。

[USB5744](https://ww1.microchip.com/downloads/en/DeviceDoc/USB5744-Data-Sheet-DS00001855F.pdf) 承担 BC1.2 握手，实际模式取决于二级 Hub 的级联检测及配置。以下为设计目标，需在样机上测量 D+/D− 和 VBUS 并核对主机行为。

|状态|目标行为|
|---|---|
|主机在线、级联和对应端口已开启|CDP，5 V / 1.5 A，可通信|
|主机断开，CAS_EN 拉低|DCP，仅充电|
|主机休眠且级联及端口供电保持|CDP 持续供电，数据挂起|
|休眠时撤销级联使能|切换 DCP|
|级联仍在，主机单独关闭端口|相应开关关闭|

需验证主机断开时一级 Hub 是否实际撤销 CAS_EN。若仍保持高电平，二级 Hub 无法仅凭此信号识别主机断开。
