import { boardPads, type Part } from "../src/model"

const modules = ["hubs", "sd", "host", "usba", "pdc", "power", "mcu", "reg"]
const names = process.argv.slice(2)
const selected = names.length ? names : modules.filter(name => Bun.file(`src/${name}.ts`).size)
if (!selected.length) throw new Error("src 下尚无可检查模块")
const full = modules.every(name => selected.includes(name)) && await Bun.file("src/polarity.ts").exists()
const parts: Part[] = full ? (await import("../src/parts")).default
  : (await Promise.all(selected.map(async name => (await import(`../src/${name}.ts`)).default))).flat()

// Axis-aligned rectangles, circles and slots are Minkowski sums of boxes and discs.
type Box = { x: number, y: number, w: number, h: number, r: number }
function gap(a: Box, b: Box) {
  const r = a.r + b.r
  const dx = Math.abs(a.x - b.x) - (a.w + b.w) / 2 + r
  const dy = Math.abs(a.y - b.y) - (a.h + b.h) / 2 + r
  return (dx > 0 && dy > 0 ? Math.hypot(dx, dy) : Math.max(dx, dy)) - r
}
function edge({ x, y, w, h }: Box) {
  return Math.min(Math.min(x, 100 - x) - w / 2, Math.min(y, 80 - y) - h / 2)
}

let errors = 0
const minima = new Map<string, { gap: number, pair: string }>()
function check(rule: string, value: number, limit: number, a: string, b = "") {
  if (value < (minima.get(rule)?.gap ?? Infinity)) minima.set(rule, { gap: value, pair: `${a} ${b}` })
  if (value < limit - 1e-7) {
    console.error(`${rule} ${a} ${b}  ${value.toFixed(4)} < ${limit} mm`)
    errors++
  }
}
const screws = [[4, 4], [96, 4], [4, 76], [96, 76]].map(([x, y]) =>
  ({ name: `M3(${x},${y})`, x, y, w: 6.6, h: 6.6, r: 3.3 }))
const bodies = parts.map(({ ref, x, y, rot = 0, body, side = "F" }) => {
  const [w, h] = rot % 180 ? [body[1], body[0]] : body
  return { ref, x, y, w, h, r: 0, side }
})
const pads = parts.flatMap(boardPads).map(p => {
  const { x, y, drill, slot, w, h } = p
  const hole = drill ? {
    x, y, w: slot && w > h ? slot : drill, h: slot && h > w ? slot : drill, r: drill / 2,
  } : null
  const r = p.shape === "circle" || p.shape === "oval" ? Math.min(w, h) / 2 : 0
  const name = `${p.ref}.${p.id || "NPTH"}`
  return { ...p, hole, r, name }
})
console.log(`${full ? "全板" : selected.join("+")}  ${parts.length} 个元件，${pads.length} 个焊盘及机械孔`)
for (const [i, a] of bodies.entries()) {
  if (edge(a) < -1e-7 && /^J/.test(a.ref)) console.log(`接口外伸 ${a.ref} ${(-edge(a)).toFixed(3)} mm`)
  else check("本体边界", edge(a), 0, a.ref)
  for (const b of screws) check("螺帽本体", gap(a, b), 0, a.ref, b.name)
  for (let j = 0; j < i; ++j) {
    const b = bodies[j]
    if (a.ref === b.ref) throw new Error(`编号冲突 ${a.ref}`)
    if (a.side === b.side) check("本体间隙", gap(a, b), 0, a.ref, b.ref)
  }
  for (const b of pads) {
    if (a.ref !== b.ref && (a.side === b.side || b.hole)) {
      check("本体对焊盘", gap(a, b.id ? b : b.hole!), 0, a.ref, b.name)
    }
  }
}
for (const [i, a] of pads.entries()) {
  const outline = a.id ? a : a.hole!
  check("焊盘板边", edge(outline), 0.2, a.name)
  for (const b of screws) check("螺帽焊盘", gap(outline, b), 0, a.name, b.name)
  if (a.slot) {
    check("槽宽", a.drill!, a.id ? 0.35 : 1, a.name)
    if (a.id) check("槽长", a.slot, 2 * a.drill!, a.name)
  } else if (a.drill) {
    check("孔径", a.drill, a.id ? 0.15 : 0.5, a.name)
  }
  if (a.hole && a.id) {
    check("孔环", Math.min(a.w - a.hole.w, a.h - a.hole.h) / 2, 0.15, a.name)
  } else if (!a.hole) {
    check("贴片焊盘尺寸", Math.min(a.w, a.h), 0.25, a.name)
  }
  for (let j = 0; j < i; ++j) {
    const b = pads[j]
    if (!a.hole && !b.hole && a.side !== b.side) continue
    if (a.hole && b.hole) check("孔间隙", gap(a.hole, b.hole), 0.45, a.name, b.name)
    const common = a.net !== null && a.net === b.net
    if (a.hole && b.id && (!common || !a.id)) check("孔对焊盘", gap(a.hole, b), a.id ? 0.28 : 0.2, a.name, b.name)
    if (b.hole && a.id && (!common || !b.id)) check("孔对焊盘", gap(b.hole, a), b.id ? 0.28 : 0.2, b.name, a.name)
    if (!a.id || !b.id) continue
    if (common && a.ref === b.ref) continue
    if (common) check("同网阻焊桥", gap(a, b), 0.1, a.name, b.name)
    else if (a.hole || b.hole) check("通孔焊盘间隙", gap(a, b), 0.1, a.name, b.name)
    else check("贴片焊盘间隙", gap(a, b), 0.15, a.name, b.name)
  }
}
if (full) {
  for (const [rule, min] of minima) console.log(`${rule} 最小 ${min.gap.toFixed(4)} mm  ${min.pair}`)
}
console.log(`发现 ${errors} 个位置或尺寸问题`)
process.exitCode = errors ? 1 : 0
