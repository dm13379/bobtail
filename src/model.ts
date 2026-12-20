export type Pad = {
  id: string
  x: number
  y: number
  w: number
  h: number
  net: string | null
  label?: string
  drill?: number
  shape?: "rect" | "circle" | "oval" | "roundrect"
  slot?: number
}

export type Part = {
  ref: string
  value: string
  mpn: string
  lcsc?: string
  footprint: string
  x: number
  y: number
  rot?: number
  side?: "F" | "B"
  pads: Pad[]
  section: string
  body: [number, number]
  note?: string
}

export function boardPads({ ref, x, y, rot = 0, side = "F", pads }: Part) {
  const quadrant = ((rot % 360) + 360) % 360 / 90
  if (!Number.isInteger(quadrant)) {
    throw new Error(`${ref}: axis-aligned board pads need a multiple of 90°, got ${rot}°`)
  }
  const cos = [1, 0, -1, 0][quadrant]
  const sin = [0, 1, 0, -1][quadrant]
  return pads.map(pad => {
    const u = side === "B" ? -pad.x : pad.x
    return {
      ...pad, ref, side,
      x: x + u * cos - pad.y * sin,
      y: y + u * sin + pad.y * cos,
      w: sin ? pad.h : pad.w,
      h: sin ? pad.w : pad.h,
    }
  })
}

// KiCad 10 Metric SMD lands in mm, [pad 2 centre, pad width, pad height].
const lands = {
  "0402": { body: [1, 0.5], R: [0.51, 0.54, 0.64], C: [0.48, 0.56, 0.62], LED: [0.485, 0.59, 0.64] },
  "0603": { body: [1.6, 0.8], R: [0.825, 0.8, 0.95], C: [0.775, 0.9, 0.95], LED: [0.7875, 0.875, 0.95] },
  "0805": { body: [2, 1.25], R: [0.9125, 1.025, 1.4], C: [0.95, 1, 1.45], LED: [0.9375, 0.975, 1.4] },
  "1206": { body: [3.2, 1.6], R: [1.4625, 1.125, 1.75], C: [1.475, 1.15, 1.8], LED: [1.4, 1.25, 1.75] },
} as const

export function passive(
  ref: string, value: string, mpn: string, lcsc: string,
  footprint: keyof typeof lands, x: number, y: number, rot: number,
  n1: string, n2: string, section: string, side: "F" | "B" = "F",
): Part {
  const land = lands[footprint]
  const family = ref.startsWith("C") ? "C" : /^(LED|D)/.test(ref) ? "LED" : "R"
  const [offset, w, h] = land[family]
  return {
    ref, value, mpn, lcsc, footprint, x, y, rot, side, section, body: [...land.body],
    pads: [
      { id: "1", x: -offset, y: 0, w, h, net: n1, shape: "roundrect" },
      { id: "2", x: offset, y: 0, w, h, net: n2, shape: "roundrect" },
    ],
  }
}

export function qfn(
  count: number, pitch: number, span: number, padW: number, padL: number,
  ep: number, nets: (string | null)[], labels?: string[],
): Pad[] {
  if (count % 4 || nets.length !== count + Number(ep > 0)) {
    throw new Error(`QFN-${count} EP=${ep} mm has ${nets.length} net assignments`)
  }
  const n = count / 4
  const pads: Pad[] = []
  for (let i = 0; i < count; ++i) {
    const edge = Math.floor(i / n)
    const offset = (i % n - (n - 1) / 2) * pitch
    const x = [-span / 2, offset, span / 2, -offset][edge]
    const y = [offset, span / 2, -offset, -span / 2][edge]
    const [w, h] = edge % 2 ? [padW, padL] : [padL, padW]
    pads.push({ id: String(i + 1), x, y, w, h, net: nets[i], label: labels?.[i] })
  }
  if (ep > 0) {
    pads.push({
      id: String(count + 1), x: 0, y: 0, w: ep, h: ep,
      net: nets[count], label: labels?.[count] ?? "EP",
    })
  }
  return pads
}
