# Pine Ledge 进度

已确认参考文件与用户粘贴的原图相同。分支未查到关联 PR，仓库按住宅名未查到议题。用户选定晴朗上午和淡暖光。图纸依据为 G0、A1 和可见部分的 A2。PLAN.md 中的各项已完成。

## 成片

最终文件为 `output/imagegen/Pine-Ledge.png`，原生 1536 × 1024 像素。Blender Cycles 生成对照样片与几何参考，内置 imagegen 根据几何参考生成照片并局部修正舞蹈室。机位、角度和材质数值只描述实验模型。成片经过生成处理，无法据此反算施工尺寸或实测光度。

## 图纸与推断

- A1、A2 给出 36 英尺面宽，A1 进深 25 英尺，A2 标高比 A1 高 10 英尺 6 英寸。24 × 12 英尺露台在图纸上沿左侧，从下坡看靠右。G0 给出深色双坡屋顶、三角窗、竖向木板、砌块和梁柱支撑的外观。
- [推断] 采用舞室地坪到卧室层 10 英尺、檐高 29.5 英尺、脊高 37.5 英尺。底层门窗尺寸、上坡遮挡处、室内布置、坡形、太阳相对朝向和湖岸位置均据插画和使用功能估算。未用真实地块测绘数据。

## 对照记录

使用同一场景，按组只改变一个因素，改变焦距时同时调距离来保持主体占幅。第二轮将参考视点提高至 32 英尺并调整到右偏 35°，再分别比较各因素。角度以正对下坡面的方向为 0°，从正面看向右为正。

| 变量 | 样片中的可见差别 | 采用的方案 |
|---|---|---|
| 焦距与水平距离 | 28 mm / 84.24 ft 使最近的柱子格外突出。75 mm / 196.02 ft 压缩露台纵深和湖景。 | 50 mm / 136.37 ft 兼顾两跨比例与柱脚间的前后关系。 |
| 机高与方位 | 6 ft 仰视时屋面几乎消失，16 ft 可见屋面但看不到露台面，25 至 32 ft 逐渐显出两者。22° 时侧墙过窄，42° 时中柱遮住底层门。 | 自舞室地面起高 32 ft，右偏 35°，水平移轴，露台外柱和底层洞口错开。 |
| 阳光 | 高度 14° 时林影大面积覆盖近景，32° 时栏板下方的投影压低。方位 +30° 和 +55° 照亮右墙，−35° 的屋面反光偏亮，−54° 时正面明亮且屋面转深。 | 高度 22°，方位 −54°，右墙保留冷色反光，柱影向右伸展。 |
| 木材和屋面 | 木材粗糙度 0.25、0.57、0.82 在此距离差异有限。屋面 0.18 的亮线集中，0.70 时明暗变化更均一。 | 木材 0.57 为中间选择，屋面 0.39 保留柔和亮线。 |
| 玻璃 | 反射率 0.025 时树影过淡，0.16 时顶部窗组偏灰白，室内层次变弱。 | 0.07 同时看得到树影和家具轮廓。 |
| 曝光与暖灯 | −0.5 EV 令雪面显灰，+0.5 EV 减弱受光雪面起伏。灯光 0.25 倍时底窗发灰，3 倍时泛橙。 | 基准 0 EV 和 1 倍暖灯，保留雪面层次与淡暖色。 |

## 复现原型

在工作区使用 Python 3.11 并安装 `study/requirements.txt` 中的依赖。下列命令按实际执行顺序输出到 `.studies/`，同组同名的文件会由后一次实验覆盖。需要保留前后两轮时应分开查看。最后一条生成写实处理所用的几何参考。

```powershell
python study/render.py camera
python study/render.py camera --angle 35 --height 32
python study/render.py light --height 32 --angle 35
python study/render.py light --height 32 --angle 35 --sun-dir -54
python study/render.py material --height 32 --angle 35 --sun-dir -54
python study/render.py exposure --height 32 --angle 35 --sun-dir -54
python study/render.py guide --height 32 --angle 35 --sun-dir -54
```

## 成片核对

可见轮廓保留对称双坡、六格高窗和三层高差。正面从上到下为四组起居层开口、三组卧室窗、一道门和三组舞室窗。右侧两层木墙各有两樘窄窗，底层开口部分受雪坡遮挡。右偏露台的三柱、两跨、四斜撑和梁下节点可辨认。砌块基座随坡埋入，三处柱脚落在雪面，木板、灰缝与屋面接缝保持不同尺度。阳光来自画面左侧，三道柱影向右，玻璃反映松林。第一版底层误出现床与床头灯，局部修正后可见连续舞室、木地板与把杆。按成片原尺寸目视未发现明显断柱、错层、悬空、重复阳台、标注或水印。未显示的背立面无法核实。

## 内置 imagegen 的原始输入记录

第一步以 `.studies/guide.png` 为输入。

```text
Use case: sketch-to-render. The input is an exact geometry and camera reference of a specific house, not a style reference. Turn this particular 3D mockup into ONE very high-resolution, 3:2 landscape, impeccably believable real-world architectural photograph, taken on location on a crystal-clear winter MORNING above Lake Tahoe, California. This is a material and setting replacement, not a redesign. Preserve the reference building exactly, superimposable silhouette, perspective, facade proportions, voids, every mullion and structural member in the exact positions of the input. The photograph should look like refined, quiet, unretouched editorial architecture photography on a full frame camera. No hint of computer graphics in the result. Highest available native detail.

Lock the actual architecture:
- Same compact 36 foot wide house cut into a steep snowy hillside which rises up on the right, two wood storeys above ONE walkout story of grey masonry. Same moderate-pitch symmetrical dark graphite standing seam metal gable roof, slim black fascia, exposed warm timber soffit. Preserve that ONE continuous low triangular clerestory immediately under the ridge, divided into exactly SIX panes by FIVE thin dark vertical mullions, apex over the center mullion. Keep the solid cedar band separating clerestory from openings below.
- Precisely trace four SEPARATE pairs on the living level beneath the clerestory: a two-lite raised-sill window, two separate pairs of taller sliding doors with a wood pier between, then one smaller two-lite raised-sill window. Preserve wall between all groups. Three bedroom window groups on middle level (three lights then two then two). On the light-medium grey concrete block walkout facade one single full-height glazed door at left, then three separate two-pane windows with masonry below them. Right side wall has two narrow single windows on each wood level as shown, one partially visible opening in the base. Dark slender frames, clean recessed reveals.
- Keep the sole offset, open, snow-dusted 24x12 ft deck outside the top level, returning to the RIGHT corner and covering only the right two thirds of the facade. Preserve exactly those THREE tall charcoal square posts landing in snow on small real concrete pads, straight dark front beam, and FOUR knee braces, one at each end and two on the center post, two equal bays. Fine straight vertical black metal balusters. Keep the full feet of the three posts visible. No extra porch, lights outside, stairs, dormers or chimney. No people, vehicles or added structures.

Replace EVERY mockup surface with the physical, tactile detail of a real, well-built understated mountain home. Rich natural honey cedar vertical narrow planks with individual subtle warm-brown variations, grain, knots, seams, cut joints, fine weathering. Satin charcoal roof metal with soft reflected sky and fine realistic raised seams, mostly bare after snow has slid, slight irregular remnants of powder. Proper 8x16-inch staggered concrete block with recessed grey mortar, light mineral variations and fine texture. Crisp metal connections and wood grain, realistic contact shadows. Clear architectural glazing simultaneously reflecting dark pine silhouettes and blue sky and revealing real rooms with depth, small traces of lived-in furnishings, subtle pale warm light only deep inside the rooms, very faint in daylight. Natural spatially varying reflections, never flat brown opaque panels or an orange glow.

Replace the entire placeholder landscape with an utterly real Sierra Nevada forest environment on a fresh snow day. A glimpse of distant deep blue Tahoe on the left through layers of irregular evergreen forest downhill, far shore and softened snowy mountain ridges under a strip of luminous clear pale blue sky. Replace faceted cliffs with gently receding mountains far in the distance. Tall, organic, varied Jeffrey pines and firs of different heights and densities frame the side edges, with detailed dark needles, rough trunks, broken branches, and irregular clumps of settling snow. Scattered smaller saplings down the slope. Keep trees off the house. Natural undulating pristine snowbanks, slight depressions against foundations, snow gathering around footings and trunks, fine grain and subtle undisturbed wind ripples. Real slope contact. Let some near pine boughs and tree shadows enter from the extreme edges for depth.
Clear directional low winter morning sunshine from frame LEFT around 22 degrees high across the front vertical cedar siding. Roof and right side cooler, soft cool blue bounce from snow into shade, bright whites with fine tonal detail, believable long tree shadows and three long post shadows to the RIGHT across uneven snow as shown. Natural balanced exposure. Keep exact downhill three-quarter right viewpoint of the mockup, level shifted 50mm lens, straight verticals, entire roof and foundations and snow around them, crisp natural focus. No flare, no fog over house, no sunset, no HDR halos, no oversaturation or aggressive sharpening. No text, numbers, watermark, diagrams, margins, panels, or border. Deliver just the single photograph.
```

第二步以第一步的图像为输入，保留最终工具返回的原生尺寸。

```text
Use case: precise-object-edit. Make one very localized correction to this photograph of Pine Ledge. Input is the photograph to preserve. Only edit what is visible INSIDE THE GLASS on the LOWEST GREY CONCRETE BLOCK FLOOR. This single walkout bottom floor is a small empty residential BALLET STUDIO, not bedrooms. Look through its three pairs of windows in the grey blocks. Remove the beds, pillows, bedside lamp and plant in this masonry level only. Replace just those tiny interiors with a single continuous quiet uncluttered dance studio with warm light maple wood flooring, pale walls, and a single subtle slim pale timber ballet barre on small brackets against the interior back wall at the same real height across the views, convincing shaded interior depth and natural winter daylight. Only subtle hints behind the real reflections of pine trees and snow on these existing panes. Do not put rails on the outside of windows. Preserve all window frames, all muntins, both panes of each window, glass reflections, sill heights, glazed door, masonry, shadows, three supporting posts and every detail outside the bottom-level glass. The three bedrooms with beds and a small lit lamp on the WOOD CLAD MIDDLE FLOOR stay exactly unchanged. Likewise leave living room, clerestory, all materials, roof, setting, forest, blue lake, trees, snow, colors, exposure, sun, scale, camera position, framing exactly as in the original. No other edits. Preserve the crisp natural architectural photographic detail and pristine resolution. One full bleed landscape 3:2 photograph at highest native resolution, ideally 3072 x 2048 pixels, no typography or watermark.
```
