# 全尺寸 SD 读卡器

第二级 USB5744 驱动 U100。网络名按集线器方向命名。`SD_TX_N/P` 到 U100 的 RX，U100 的 TX 经 C100、C101 各串 100 nF 到 `SD_RX_N/P`。`SD_D_N/P` 提供 USB 2.0 通路。

## 供电和配置

- [Genesys GL3224 数据手册](https://datasheet.lcsc.com/datasheet/pdf/5c4f88684f5251afc47f0c71b7afbb47.pdf?productCode=C157357) 图 3.2、表 3.2、图 7.2 和表 8.1 指定 OIY04 使用 5 × 5 mm、0.5 mm 脚距的 QFN32，裸焊盘接地。R100 按表 3.2 选 680 Ω ±1%。Y100 为 25 MHz、12 pF 负载晶体，两颗 18 pF 电容按约 3 pF 等效杂散电容选值。首件须确认起振及频差。
- [TPS2065 数据手册](https://www.ti.com/lit/ds/symlink/tps2065.pdf) 表 5-1 对应 DBV 封装。U102 从 `V5` 经限流开关向 U100 的 15 脚供电。EN 和开漏 OC 接到同一根 `SD_PWR`，由 USB5744 使能并监测过流。U100 的片内稳压器生成 `GL_VDD33` 和 `GL_VDD12`。24 脚 `GL_VUHSI` 独立去耦，26 脚 `SD_VCC` 通过片内开关给卡供电。读卡器与卡片都从本机取电。
- U101 为 GL3224 表 6.1 列出的 [W25X20CL](https://www.lcsc.com/product-detail/C34591.html) 2 Mbit SPI NOR。外部 Flash 支持厂商镜像和升级。量产前需向 Genesys 确认对应芯片版本的镜像和烧录流程。[MuseLab 的实测](https://www.muselab-tech.com/kai-yuan-usb3-0-du-qia-qi/)提示缺少 SPI 固件时吞吐量可能受限。该实测只说明配置影响性能，不能作为本板的速率验收结果。固件不在本任务内。

## 卡座和保护

[Hirose DM1AA-SF-PEJ(82) 图纸](https://datasheet.lcsc.com/datasheet/pdf/c63368593db46fd1092132823b10799a.pdf?productCode=C506790) 的 9 个卡脚由 `DAT3`、`CMD`、地、`SD_VCC`、`CLK`、地、`DAT0`、`DAT1`、`DAT2` 顺序连接。J100 公共触点和 4 个屏蔽焊脚接地。卡片插入时 CD 闭合，写入使能时 WP 闭合。U100 的 29、28 脚内置上拉。两个定位孔直径均为 1.3 mm。卡座口向右，外伸 0.85 mm，外壳需为推入和弹出留出空间。

D100、D101 按 [TI TPD4E1U06 第 4 节](https://www.ti.com/lit/ds/symlink/tpd4e1u06.pdf) 保护四根数据线、命令、时钟、卡检测和写保护信号。首件应以已知支持 UHS-I 的卡验证枚举速率、插拔、写保护和持续读写，量测 U100 输入电压在 4.75–5.25 V 范围内。5 Gb/s 指 USB 链路，文件传输速度还受卡和共享上行链路限制。
