# 全尺寸 SD 读卡器

[立创 C157357](https://www.lcsc.com/product-detail/USB-Converters_Genesys-Logic-GL3224-OIY04_C157357.html) 对应 GL3224-OIY04，QFN32，5 × 5 mm。[Genesys Logic 数据手册](https://datasheet.lcsc.com/lcsc/1808301211_Genesys-Logic-GL3224-OIY04_C157357.pdf) 表 3.2 给出 32 引脚接线。[封装图 7.2](https://atta.szlcsc.com/upload/public/pdf/source/20171227/C157358_15143567147111208572.pdf#page=24) 标明间距 0.5 mm，裸露焊盘典型 3 mm，范围 2.6 至 3.3 mm。U501 采用 3.1 mm 中心焊盘接地。

二级 Hub 的 TX 接 U501 的 4、5 脚。U501 的 1、2 脚经 C518、C519 串联 100 nF 回到 Hub RX。31、32 脚接 USB 2.0 D−、D+。R501 将 RTERM 以 680 Ω ±1% 接地。晶体 [Y501](https://www.digikey.com/en/products/detail/abracon-llc/ABM8-25-000MHZ-B2-T/24833530) 为 25 MHz，两个 30 pF 电容串联等效 15 pF，按 3 pF 杂散估算目标负载 18 pF。首板需测起振和频偏。采用芯片上电复位和内部启动，SPI 与活动灯悬空，量产前需验证该批次无外置 Flash 时 USB 枚举及 SD 单槽行为。

[U502](https://www.ti.com/lit/ds/symlink/tps2051b.pdf) 为高有效限流开关，SD_EN 上拉会允许供电，关断由 Hub 拉低控制。OC 为悬空开漏输出，U502 自身执行限流和过热保护。+5V 按 0.5 A 连续预留 2.5 W，需测读卡峰值电流和线性稳压热耗散。GL_3V3 与 GL_1V2 分别连接片内稳压的模拟、数字供电引脚并各自去耦，与系统同电压轨隔离。原厂表将 AVDD、DVDD 统一列为 P，符号以同一电压的一个 DVDD 脚代表内部稳压输出。GL_VIO 来自 24 脚，给 CMD 和 DAT 上拉供电，随总线模式切换。26 脚为卡电源。R502 在 CLK 源端串联 22 Ω，需通过 UHS 切换和读写波形验证阻尼。

[J501 原厂图纸](https://www.we-online.com/components/products/datasheet/693063010911.pdf) 第 1、2 页给出焊盘与端子。采用现行 Würth 693063010911，复用 KiCad SD_TE_2041021 的焊盘几何，采购按 BOM 的 Würth 料号。信号焊盘 1 × 1.5 mm，检测焊盘 0.7 × 1.5 mm，四个外壳焊盘 1.5 × 2.8 mm 接地，定位孔直径 1.1 与 1.6 mm，孔距 21 mm。10 为插卡检测，11 为写保护，使用控制器内部上拉。D501–D509 用 [ESD9L3.3ST5G](https://www.onsemi.com/pdf/datasheet/esd9l-d.pdf) 保护信号、卡电源与开关触点。

**放行前待核** 原厂完整尺寸图与复用封装逐点叠合、定位柱公差、禁布区、右侧壳体开口和卡片拔出空间。需实测空槽、锁卡、读写、热插拔、ESD、休眠唤醒和 USB 2.0 回落。资料核对不能替代这些验证。
