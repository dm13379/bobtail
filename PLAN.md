# 实施顺序

以下各项均遵守会话中的 AGENTS.md、`task.md`、`task-README-before.md` 和 tscircuit 技能。设计与验证由不同任务分别负责。

1. 定义统一元件、引脚、坐标和网络表示，固定工具依赖。
2. 依据数据手册核对互连与额定值，按功能区分别定义电路和器件位置。自定义焊盘遵循 FOOTPRINTS.md。
3. 汇总元件，生成 tscircuit 原理图和 PCB。按 SCHEMATIC_PLACEMENT.md 组织原理图，检查网络、元件位置和板框。
4. 结合 JLC04161H-7628 叠层安排供电、参考层与差分对，完成布线。
5. 核对连通、间距、短路、关键走线及制造数据。整理物料表、库存例外、制板文件和检查报告，记录未验证项。
6. 固化 `hardware/routes.json`。由 PCB 负责人从该文件导出 KiCad 工程、Gerber 和钻孔。复现命令使用独立的 `build/replay/` 目录，重新布线的候选板使用 `build/candidate/`。
