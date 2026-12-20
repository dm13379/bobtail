# USB 差分布线与阻抗核对

**设计目标为 90 Ω。** 38 组 SuperSpeed 网络段共用 952.871 mm 外层铜线，按两根线合计。其中 **77.72%** 满足下表两类平行截面的几何条件。其余部分含落脚、汇合、转弯、调长与缩颈。这个百分比衡量版图几何覆盖率，无法证明整条链路在 5 Gb/s 下符合阻抗、反射或眼图要求。

| 外层布线 | 线宽 mm | 边到边间距 mm | 中心距 mm | 准静态差分阻抗 Ω |
|---|---:|---:|---:|---:|
| 常规平行段 | 0.215 | 0.135 | 0.350 | 90.12 |
| USB-A 插座平行引出 | 0.413 | 1.587 | 2.000 | 90.22 |

按每条线的平面中心线长度加权。对同层、同宽、平行的反相信号线，取轴向投影交集，要求中心距偏离对应目标不超过 0.005 mm。平行段只计一次，折返方向不影响判定。常规间距占总长 75.87%，USB-A 宽距平行段共 17.600 mm。比例不含过孔的垂直长度，也不剔除延伸进焊盘的线段。两根线各自求和，随后合并。

- USB-A 插座到 ESD 器件的汇合段宽 0.386 mm。中心距 1 mm 时平行截面估算 90.25 Ω。实际两线斜向汇合，整段归入例外。
- SuperSpeed 逃线局部缩至 0.110 mm，共 12.424 mm。最小几何覆盖率出现在约 1.5 mm 的 `SD_RX_AC` 电容引出段，只有 3.32%。较长的偏离段见 `H12_RX_N` 和 `SD_TX_N` 的调长折线。单条偏离直线最长 2.85 mm，位于 `C2_TX_N`。
- 38 组 SuperSpeed 网络段共用 40 个信号过孔，每组两根线的过孔数相等。7 组 USB 2.0 信号另列。USB-C 的 D+/D− 要连接两排触点，`HOST_D`、`C1_D`、`C2_D` 两线间有不等数量的过孔。带分支网络的总长不能直接换算端到端时差。

## 端到端检查

[逐段表](differential.csv) 列出 P/N 平面线长、差长、过孔数、缩颈、非平行段和两种覆盖率。`coupled_percent` 只统计常规间距，`nominal_geometry_percent` 加入 USB-A 的 2 mm 节距平行段。[偏离位置表](differential-exceptions.csv) 按板左上角为原点记录坐标，单位为 mm。层号 0 和 3 对应顶层和底层。表内分别标记 `neck`、`convergence`、`breakout` 及 `via`。

[完整路径表](differential-channels.csv) 从集线器实脚的 DP、DM 分别出发，依照实际网络穿过隔直电容和 HD3SS3220、HD3SS3212 的每个可选通道。表中 P/N 列以起点的物理极性为准。每个 USB-C 口的两个方向各检查收发两对。再计入两个 USB-A、级联和 SD 读卡器，共 20 条 SuperSpeed 路径。最大平面差长 **0.11734 mm** 位于 `HOST_TX2`。以常规截面的奇模传播时延 5.798 ps/mm 估算，差约 **0.68 ps**。该估算忽略器件内部延迟、耦合随位置的变化及过孔效应。

按 [TI 对 SuperSpeed 独立极性反转的说明](https://www.ti.com/lit/ds/symlink/tusb7340.pdf#page=33) 和 [USB-IF 链路层试验 TD.6.1](https://www.usb.org/sites/default/files/USB%203%202%20Link%20Layer%20Test%20Specification%202024%2003%2003.pdf#page=67)，在 `src/polarity.ts` 中对 11 对 SuperSpeed 端子调整 P/N，以减少交叉。涉及级联 C61/C65 与 U2、主机 C150/C151 与 U150，以及输出复用器 U251 和 U301。所有 USB 2.0 对保持原极性。逐脚映射见[电气检查](electrical.md)。样机仍须验证正反插和接收端极性训练。

## 整板集成和参考面

锁定的 [routes.json](routes.json) 与差分预布线中的 1,080 条 USB 线段和过孔逐项匹配。L2 没有非地走线。L4 的 SuperSpeed 铜线与 L3 非地走线之间最小投影边距为 0.3025 mm，位于 `HOST_RX1_N` 与 `HOST_CC1`。这个边距只比较线段。

最终填铜核对使用下列原始文件。重新导出或转换换行符会改变文件摘要，可用文末命令重新测量。

| 文件 | SHA-256 |
|---|---|
| `routes.json` | `69D24EEAFDCE540E5DECED78B9B4B08F0CFD2DCC54F9CC9DC461033C16B112EE` |
| `Bobtail.kicad_pcb` | `4EAA7CFE4C266227C1467B0BBD8F9DBC04C891890DF106EFF2A9EEED2E38F15C` |

另从 [KiCad 10 布线板](Bobtail.kicad_pcb) 读取填充后的 GND 多边形，扣除钻孔和槽孔。将 SuperSpeed 线段的中心线垂直投影到对应内层，测量落在地铜上的长度。这个指标独立于平行线几何覆盖率。

| 外层 | 参考层 | 中心线长度 mm | 地铜覆盖 | 未覆盖段数 | 最长未覆盖段 |
|---|---|---:|---:|---:|---|
| L1 | L2 | 842.511 | 97.59% | 47 | USB-A 信号通孔处 0.8005 mm |
| L4 | L3 | 110.360 | 86.41% | 40 | `HOST_RX_P` 换层处 0.4357 mm |

87 段未覆盖位置均以同网信号孔为端点。L3 有一片局部地铜位于 `C2_TX2_P` 的 1.8375 mm 和 `C2_TX2_N` 的 1.5756 mm 下方，地过孔位于 (40.9, 71.1) 和 (39.8, 73.7) mm。中心线投影没有评估周围回流空间、转层电感或串扰。这些测量不能代替三维电磁分析或实物验证。

## 截面模型与复现

[JLCPCB 四层叠层](https://jlcpcb.com/features/4-layer-pcb) 和[阻抗参数](https://jlcpcb.com/impedance) 给出 JLC04161H-7628 的外铜厚 0.035 mm、邻层介质厚 0.2104 mm、介电常数 4.4。阻焊介电常数 3.8，基材及线间厚 0.03048 mm，线上厚 0.01524 mm。模型采用矩形导体，假定侧面阻焊与顶部同厚，顶层参考 L2，底层参考 L3。

脚本在两线的奇模对称面和连续参考平面设零电位，用二维有限体积法分别求实际介质与真空中的奇模电容 C 和 C₀，计算 Zdiff = 2/(c√(CC₀))。常规平行段在 10、5、2.5 μm 网格下分别为 89.60、89.99、90.12 Ω。模型不含邻铜、参考面开窗、孔洞、蚀刻偏差、损耗或频散。下单前需由板厂按实际压合和补偿参数复核，并用阻抗测试条、TDR 与实物高速链路验证。

在项目根目录执行以下命令。最后一步按网络、层、宽度、端点和过孔尺寸比对冻结预布线与整板，坐标取至 0.000001 mm。若整板 USB 几何发生变化，脚本列出有差异的网络并退出。

```powershell
bun run parts
python tools/diff_impedance.py 0.215 0.135 --sweep
python tools/diff_impedance.py 0.413 1.587
python tools/diff.py
python -X utf8 tools/diff_report.py hardware/routes.json --reference build/diff.json --board hardware/Bobtail.kicad_pcb
```
