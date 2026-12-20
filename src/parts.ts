import hubs from "./hubs"
import sd from "./sd"
import host from "./host"
import usba from "./usba"
import pdc from "./pdc"
import power from "./power"
import mcu from "./mcu"
import reg from "./reg"
import type { Part } from "./model"

const parts: Part[] = [...hubs, ...sd, ...host, ...usba, ...pdc, ...power, ...mcu, ...reg]
export default parts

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

if (typeof Bun !== "undefined" && import.meta.main) {
  const refs = new Set<string>()
  for (const { ref } of parts) {
    if (refs.has(ref)) throw new Error(`Duplicate reference: ${ref}`)
    refs.add(ref)
  }
  const pads = parts.flatMap(boardPads)
  Promise.all([
    Bun.write("build/parts.json", JSON.stringify(parts)),
    Bun.write("build/flat.json", JSON.stringify(pads)),
  ]).then(() => console.log(`${parts.length} parts, ${pads.length} pads`))
}
