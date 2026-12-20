# tscircuit 设计与检查

`index.circuit.tsx` 使用 `src/parts.ts` 的同一组器件生成 22 张 A4 原理图和 100 × 80 × 1.6 mm 四层板。每张图上的同名网络互通。连接器中 A1、B1 等字母数字脚号保留在引脚标签中。逐页查看用 `hardware/bobtail-schematic.svg`，CLI 的 `schematic.png` 只显示第一页。

## 复现

使用 Bun 1.5 和 tscircuit 0.0.3376，在仓库根目录执行以下命令。

```powershell
bun install --frozen-lockfile
bunx tsc --noEmit
bun run tools/tsci.ts --placement
tsci check source build/placement.circuit.json
tsci check pin_specification build/placement.circuit.json
tsci check netlist index.circuit.tsx
tsci check schematic-placement build/placement.circuit.json
tsci check placement build/placement.circuit.json
tsci build --disable-parts-engine --pcb-png --schematic-png index.circuit.tsx
bun run tools/tsci.ts
tsci check shorts hardware/bobtail.circuit.json
tsci check pcb-style hardware/bobtail.circuit.json
tsci export hardware/bobtail.circuit.json -f schematic-svg -o bobtail-schematic.svg
tsci export hardware/bobtail.circuit.json -f pcb-png -o bobtail-pcb.png
```

`--placement` 只生成布线前的布局快照，保留未布线端口诊断。完整生成时，`src/render.tsx` 通过本地 `autorouter.algorithmFn` 导入 `hardware/routes.json`。可用 `bun run tools/tsci.ts build/routes.json` 核对新一版走线。脚本将诊断写入 Circuit JSON，发现错误时以非零状态结束。

## 已核对

- 382 个原理图符号、281 个网络。脚本按器件与绝对坐标比对 1,420 个焊盘及定位孔的层面、网络、外形尺寸、钻孔和 24 个镀槽，另核对四角直径 3.2 mm 的安装孔。
- `bunx tsc --noEmit` 与 `tsci build` 均退出 0。已查看原理图和 PCB 渲染图。默认 Gerber 位图短路检查未发现短路，`pcb-style` 未发现走线风格问题。CLI 另提示不能把部分支路转存为内置分阶段布线缓存。工程直接从 `hardware/routes.json` 重放，CLI 与独立脚本输出的电气网络、走线、过孔和焊盘逐项相同。
- 2,834 条折线在经过焊盘处增加两个接触点，得到 5,351 段同网、同层、同宽的连续线段。脚本核对每段的起点、方向、共线及终点，未增加横向铜线。另有 16 个直连正反面焊盘的过孔以同坐标上下层接触点表示，因此 Circuit JSON 共含 2,852 条 `pcb_trace`。804 个过孔全部贯穿四层，钻孔均为 0.20 mm，494 个外径为 0.40 mm，310 个外径为 0.45 mm。盘中孔需要填孔盖铜。
- 四层均设 GND 覆铜，内层退让 0.15 mm，外层 0.50 mm，板边 0.35 mm。安装孔周围半径 3.3 mm 禁铜，三只 USB-C 插座的正面前端 7 × 5.65 mm 禁铜。插座自身外壳允许覆盖该区域。两套工具分别求解覆铜，具体边界以 KiCad 重填的制造文件为准。
- 依据 [JLCPCB 工艺能力](https://jlcpcb.com/capabilities/pcb-capabilities)，铜线与过孔铜采用 0.10 mm 间距。tscircuit 将过孔铜间距与焊盘间距共用一个参数。异网 SMD 焊盘另按 0.15 mm 检查，实测最小值 0.15 mm。KiCad 使用 `Bobtail.kicad_dru` 区分焊盘及孔类别。
- `source`、`netlist`、`schematic-placement` 与 `placement` 的 DRC 没有错误。引脚规范检查另报 28 条器件无独立电源脚和 6 条无地脚警告。ESD 器件及 MOSFET 没有相应的供电脚。为保留并联引脚和散热焊盘，六只 MOSFET 采用 `chip` 符号，CLI 另给出六条 Q 位号建议。
- 位置优化器按外接范围建议移动 C103。J100 实际本体止于板坐标 y = 36.95 mm，C103 始于 y = 37.45 mm，间隔 0.50 mm。另有 C104、D254、D304、R253、R265、R266、R303 的旋转建议。保留与实际焊盘和布线匹配的方向。布线难度预估在占用约 5.7 GB 内存且超过 7 分钟未返回后停止，无此项评分。
