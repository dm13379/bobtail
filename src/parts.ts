import hubs from "./hubs"
import sd from "./sd"
import host from "./host"
import usba from "./usba"
import pdc from "./pdc"
import power from "./power"
import mcu from "./mcu"
import reg from "./reg"
import { boardPads, type Part } from "./model"
import { applyPolarity } from "./polarity"

const parts: Part[] = [...hubs, ...sd, ...host, ...usba, ...pdc, ...power, ...mcu, ...reg]
applyPolarity(parts)
export default parts
export { boardPads }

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
