# 采购与库存

2026-12-20 核对单板用料。全板 382 件、105 种制造商型号，逐一匹配了 JLCPCB 编号。103 种型号的库存覆盖一块板的装配数量。下列两种共 3 件需要另行采购或确认替代。

| 位号 | 数量 | 缺货型号 | 采购建议 |
|---|---:|---|---|
| U250、U300 | 2 | [ST TCPP02-M18 · C3662929](https://jlcpcb.com/partdetail/C3662929) | 两路 USB-C 的保护、VCONN 和电源通路控制都需要此芯片。可向 [LCSC](https://www.lcsc.com/product-detail/C3662929.html) 询价并确认代贴条件，或使用 JLCPCB 全球采购。 |
| R461 | 1 | [YAGEO RT0402BRE0790K9L · C853429](https://jlcpcb.com/partdetail/C853429) | 5 V 反馈电阻。候选 [TE CPF0402B90K9E1 · C2079068](https://jlcpcb.com/partdetail/C2079068) 查询时有 9 件。两者均为 0402、90.9 kΩ、±0.1% 薄膜电阻。[TE 规格](https://www.te.com/en/product-2-1879216-5.html) 为 63 mW、±25 ppm/°C，原件为 62.5 mW、±50 ppm/°C。BOM 保留原型号。 |

[BOM](../hardware/BOM.csv) 以制造商型号和板上封装名分组，共 106 行。[例外清单](../hardware/stock-exceptions.csv) 仅含未满足单板需求的行。两份文件中的 `JLC Stock` 均为查询快照，未计损耗、最小采购量或批量装配需求。下单前用 [JLCPCB BOM 工具](https://jlcpcb.com/parts/bom-tool/) 复核备料量和可用库存。

本次查询中，95 种型号的库存来自 JLCPCB 零件页。另 10 种的页面查询超时，库存来自 tscircuit 的 JLCPCB 目录，制造商名称另经 JLCPCB 或 LCSC 公开页面核对。来源见 `Source` 和 `Manufacturer URL`。重新查询时若只有目录返回结果，制造商名称可能留空。

`TPD2EUSB30ADRTR` 两行共用 [C94934](https://jlcpcb.com/partdetail/C94934)，单板合计 16 件。两行保留了各自的焊盘名称，便于与贴片文件核对。USB-A 端口的 6 件使用 `TI_DRT-3`，焊盘 0.30 × 0.30 mm，排距 0.85 mm。USB-C 端口的 10 件使用 `SOT-9-DRT`，焊盘 0.25 × 0.32 mm，排距 1.00 mm。两种图形都是三焊盘。

## 重建

在仓库根目录依次运行以下命令。Python 仅用标准库。联网查询需要能执行 `tsci`。

```sh
bun run parts
python tools/bom.py --refresh
```

省略 `--refresh` 时复用 `build/bom/` 中当日的查询结果。脚本按 JLCPCB 编号核对公开产品页的型号、封装、`availability` 和 `overseasStockCount`。产品页不可用时使用 `tsci search --jlcpcb` 目录，并在 `Source` 列中注明来源。`Checked UTC` 为本次查询时刻。脚本按同一型号所有位号的总需求判断库存，无法核实的项目也会进入例外清单。库存核对不包含电气特性或焊盘兼容性认证。
