# USB-C PD 集线器协作约定

需求见 `task.md`，设计源采用 tscircuit。按会话中的 AGENTS.md 和 tscircuit 技能工作。用户允许用专用布线程序配合 tscircuit。每人只编辑和提交分配给自己的文件。仓库未配置远端。

各模块 `src/{hubs,sd,host,usba,pdc,power,mcu,reg}.ts` 从 `./model` 导入类型和函数，默认导出 `Part[]`。元件编号全板唯一，网络名区分大小写，空脚用 `null`。型号和采购号分开，未确认的采购号留空并说明。

- 板框 100 × 80 mm。左上角为原点，向右、向下为正。元件原点用板上坐标，焊盘中心、宽高及本体尺寸用正面未旋转的局部坐标。背面先镜像局部 x，再按 `rot` 顺时针旋转，单位为度。
- `drill` 为孔径或槽宽，`slot` 为沿局部焊盘长轴的槽总长。无编号孔为非金属化机械孔。PCB 后端统一加入 4 个直径 3.2 mm 的安装孔，孔心距相邻两板边各 4 mm。
- `passive` 使用 KiCad 10 公制焊盘，1 脚在左。C 前缀取电容，D 或 LED 前缀取 LED，其余取电阻。LED 阴极接 1 脚。特殊封装请按数据表定义。
- `qfn` 适用于方形四边等距封装。1 脚从左上向下，`span` 为两排焊盘中心距，`padW` 沿引脚排列方向，`padL` 沿引脚伸出方向。网络数组首项对应 1 脚，`ep > 0` 时最后一项对应中心焊盘。
- `bun run src/parts.ts` 生成 `build/parts.json` 和 `build/flat.json`。后者为焊盘的板上绝对坐标，含变换后的宽高、元件编号与板面。
- `bun tools/placement.ts host hubs` 检查指定模块。省略模块名则检查已有模块，齐备后按全板极性映射检查。程序将单独报告连接器外壳伸出板边的尺寸，以便核对插拔空间。元件本体用以元件原点为中心的矩形近似，圆角矩形焊盘按外包矩形保守计算。规则依据 [JLCPCB 制造能力](https://jlcpcb.com/capabilities/pcb-capabilities)，未覆盖装配公差、插头模型或返修间距。
