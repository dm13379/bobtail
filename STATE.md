# 会话状态

- 工作区初始只有需求文件 `task.md` 和本地初始提交。Git 未设置远端，未关联 GitHub 议题或拉取请求。
- 用户已同意使用专用布线程序并保留 tscircuit 设计源。固件不在本次范围内。
- 可用工具包括 Bun 1.5.0、tsci 0.0.3376、KiCad 10 和 Python。
- 已定义元件数据和坐标约定，详见 `task-README-before.md` 与 `src/model.ts`。
- 8 个电路模块和 SS 极性表已汇总。D152 方向、四个 CC 电容与输入电源料号更新后的机械结果见 `hardware/placement.txt`。共 382 个器件、1420 个焊盘及机械孔，未发现位置或尺寸问题。
- 已配置 `bun run fabricate` 复现锁定布线，`bun run reroute` 为修改后的设计生成候选板。入口、依赖、数据和各功能区说明见 `README.md`。
- 布线交付以 `hardware/routes.json` 为准，制造导出由 KiCad 10 执行。布线、导出与交付审核结论见 `hardware/checks.md`，请勿将 `build/` 下的中间文件当作发布版。
- 采购结果见 `docs/sourcing.md`。U250 和 U300 共用一种缺货型号，装配前需确认两颗 TCPP02-M18 的供应。
- 交付包保留需求、设计源、原理图、PCB、制造文件、工具、依赖锁定和各项说明。源码从 `index.circuit.tsx` 和 `src/` 读取，重建方法见 `README.md`。压缩包本身和调试缓存不进入版本库。
