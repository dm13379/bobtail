import type {} from "tscircuit"
import { Fragment } from "react"
import type { Pad, Part } from "./model"
import sheets from "./renderSheets"

const supplies = new Set(["V3V3", "V1V2", "V5", "VIN24", "C1_VBUS", "C2_VBUS", "C1_RAW", "C2_RAW"])
const xPos = (mm: number) => mm - 50
const yPos = (mm: number) => 40 - mm
const layers = ["top", "inner1", "inner2", "bottom"] as const
export type Routing = {
  tracks: { net: string, layer: number, width: number, points: number[][] }[]
  vias: { net: string, x: number, y: number, size: number, drill: number }[]
}

// Keep the source-net references resolved by tscircuit when replaying the
// board's dedicated router. A trace can be one branch of a multi-drop net.
function routedCopper(routes: Routing, nets: string[]) {
  const traces = routes.tracks.map(({ net, layer, width, points }, index) => {
    const n = nets.indexOf(net)
    if (n < 0) throw new Error("Unrecognised routed net " + net)
    return {
      type: "pcb_trace",
      pcb_trace_id: "pcb_trace_" + index,
      source_trace_id: "source_net_" + n,
      connection_name: "source_net_" + n,
      route: points.map(([x, y]) => ({
        route_type: "wire", x: xPos(x), y: yPos(y), width, layer: layers[layer],
      })),
    }
  })
  return {
    local: true,
    allowViaInPad: true,
    algorithmFn: async (input: { connections: { name: string }[] }) => {
      const callbacks = new Map()
      return {
        on(event: string, callback: Function) { callbacks.set(event, callback) },
        start() {
          callbacks.get("complete")({ traces })
        },
        stop() { callbacks.clear() },
        getOutputSimpleRouteJson: () => ({ ...input, traces }),
      }
    },
  }
}

function land(pad: Pad, pin: string) {
  const { w, h, x, y, drill, shape, slot } = pad
  const xy = { pcbX: x, pcbY: -y }
  const props = { ...xy, portHints: [pin] }
  const radius = shape === "roundrect" ? Math.min(w,h) * 0.2 : 0
  if (!pad.id) return <hole {...xy} diameter={drill} />
  if (!drill) {
    if (shape === "circle") return <smtpad {...props} shape="circle" radius={w/2} />
    if (shape === "oval") return <smtpad {...props} shape="pill" radius={Math.min(w,h)/2} width={w} height={h} />
    return <smtpad {...props} shape="rect" width={w} height={h} cornerRadius={radius} />
  }
  if (shape === "circle") return <platedhole {...props} shape="circle" holeDiameter={drill} outerDiameter={w} />
  const hole = { holeWidth: w > h && slot ? slot : drill, holeHeight: w <= h && slot ? slot : drill }
  if (shape === "oval") return <platedhole {...props} {...hole} shape="pill" outerWidth={w} outerHeight={h} />
  const rect = { rectPadWidth: w, rectPadHeight: h, rectBorderRadius: radius }
  if (slot) return <platedhole {...props} {...rect} {...hole} shape="pill_hole_with_rect_pad" />
  return <platedhole {...props} {...rect} shape="circular_hole_with_rect_pad" holeDiameter={drill} />
}

function component(part: Part, sheet: string, schX: number, schY: number) {
  const { ref, pads, mpn, value } = part
  const pins = [...new Map(pads.filter(p => p.id).map(p => [p.id, p])).values()]
  if (pins.every(p => /^\d+$/.test(p.id))) pins.sort((a,b) => +a.id - +b.id)
  const numberOf = (pad: Pad) => "pin" + (1 + pins.findIndex(p => p.id === pad.id))
  const pinLabels: Record<string, string> = {}
  const pinAttributes: Record<string, { requiresPower?: boolean, requiresGround?: boolean, isPassive?: boolean, isInput?: boolean }> = {}
  const connections: Record<string, string> = {}
  const noConnect: string[] = []
  for (const [i, pad] of pins.entries()) {
    const pin = numberOf(pad)
    const label = (pad.label ?? pad.net ?? "NC").replace(/\+/g, "_P").replace(/-/g,"_N").replace(/[^a-zA-Z0-9_]/g,"_")
    pinLabels[pin] = String(i + 1) === pad.id ? label : pad.id + "_" + label
    if (/^(?:A|D|P)?(?:GND|VSS)/.test(label) && pad.net === "GND") pinAttributes[pin] = {requiresGround: true}
    else if (/^(?:A|D)?(?:VDD|VCC|VBAT|VBUS|VIN|VS$|IN\d?$|IN_SYS)/.test(label) && pad.net) pinAttributes[pin] = {requiresPower: true}
    else if (/^Q/.test(ref) && label==="G") pinAttributes[pin] = {isInput: true}
    else if (/^[JYDQ]/.test(ref)) pinAttributes[pin] = {isPassive: true}
    if (pad.net) connections[pin] = "net." + pad.net
    else noConnect.push(pin)
  }
  const direction = !ref.startsWith("J") ? undefined : /SWD/.test(value) ? "from_above" : "from_bottom"
  const props = {
    name: ref, manufacturerPartNumber: mpn, allowOffBoard: direction === "from_bottom",
    supplierPartNumbers: part.lcsc ? { jlcpcb: [part.lcsc] } : undefined,
    pcbX: xPos(part.x), pcbY: yPos(part.y), pcbRotation: -(part.rot ?? 0),
    layer: part.side === "B" ? "bottom" as const : "top" as const,
    footprint: <footprint insertionDirection={direction}>
      {pads.map((p,i) => <Fragment key={i}>{land(p, numberOf(p))}</Fragment>)}
      <courtyardrect width={part.body[0]} height={part.body[1]} strokeWidth={0.05} />
    </footprint>,
    schX, schY, schSectionName: sheet + "Group", schSheetName: sheet, connections,
  }
  const xtal = value.match(/^([\d.]+MHz)\s+(?:CL)?([\d.]+pF)/i)
  if (/^Y\d/.test(ref) && xtal) return <crystal key={ref} {...props} frequency={xtal[1]}
    loadCapacitance={xtal[2]} pinVariant={pins.length === 4 ? "four_pin" : "two_pin"} />
  if (pins.length === 2) {
    const [a, b] = pins.map(p => p.net ?? "")
    const schRotation = b.endsWith("_HOLD1") ? 0 : b.endsWith("_HOLD2") ? 180 : a === "GND" || supplies.has(b) ? 90 : 270
    const text = value.replace(/[μµ]/g, "u").replace(/\s+/g, "")
    const c = text.match(/^([\d.]+)([pnum]?)F/i)
    const r = text.match(/^([\d.]+)([kKMm]?)/)
    const l = text.match(/^([\d.]+)([pnum]?)H/i)
    if (/^C\d/.test(ref) && c) return <capacitor key={ref} {...props} schRotation={schRotation} capacitance={c[0]} />
    if (/^R\d/.test(ref) && r) {
      const scale = r[2] === "m" ? 0.001 : r[2] === "M" ? 1e6 : r[2] ? 1000 : 1
      return <resistor key={ref} {...props} schRotation={schRotation} resistance={+r[1]*scale} />
    }
    if (/^L\d/.test(ref) && l) return <inductor key={ref} {...props} schRotation={schRotation} inductance={l[0]} />
    if (pins[0].label==="K" && pins[1].label==="A") return <diode key={ref} {...props}
      variant={/TVS|ESD/i.test(value) ? "tvs" : "standard"}
      schRotation={b.includes("_HOLD") ? schRotation : 90} pinLabels={{pin1:"cathode",pin2:"anode"}} />
    if (/^LED/.test(ref) || /^D\d/.test(ref) && /(red|blue|green|yellow|amber)/i.test(value)) return <led key={ref} {...props} schRotation={270} pinLabels={{pin1: "cathode", pin2: "anode"}} schDisplayValue={value} />
  }

  const half = Math.ceil(pins.length / 2)
  const order = pins.map(numberOf)
  const schPinArrangement = pins.length === 2
    ? { topSide: [aPowerPin(pins)], bottomSide: [aPowerPin(pins) === 1 ? 2 : 1] }
    : { leftSide: order.slice(0, half), rightSide: order.slice(half) }
  const ic = { ...props, pinLabels, pinAttributes, noConnect, schPinArrangement, schCombineSameNamedPins: false }
  if (/^J/.test(ref)) return <connector key={ref} {...ic} />
  return <chip key={ref} {...ic} />
}

function aPowerPin(pins: Pad[]) {
  return pins[0].net === "GND" || supplies.has(pins[1].net ?? "") ? 2 : 1
}

function pages(parts: Part[]) {
  const remaining = new Map(parts.map(p => [p.ref, p]))
  const pages = sheets.map(({title, rows}, index) => {
    const name = "Sheet" + (index + 1)
    return <Fragment key={name}>
      <schematicsheet name={name} displayName={title} sheetIndex={index} />
      <schematicsection name={name+"Group"} displayName={title} />
      {rows.flatMap(([x,y,refs,pitch=0]) => refs.split(" ").map((ref,i,row) => {
        const part = remaining.get(ref)
        if (!part) throw new Error("Missing or repeated schematic symbol " + ref)
        remaining.delete(ref)
        return component(part, name, x+(i-(row.length-1)/2)*pitch, y)
      }))}
    </Fragment>
  })
  if (remaining.size) throw new Error("Unplaced schematic symbols " + [...remaining.keys()].join(", "))
  return pages
}
export function renderBoard(parts: Part[], routes?: Routing) {
  const nets = [...new Set(parts.flatMap(p => p.pads.flatMap(t => t.net ? [t.net] : [])))]
  return <board title="Bobtail · USB 3.2 Gen 1 / Dual USB PD" width={100} height={80}
    layers={4} thickness={1.6} material="fr4" doubleSidedAssembly
    minTraceWidth={0.1} minTraceToPadEdgeClearance={0.1} minPadEdgeToPadEdgeClearance={0.1}
    minViaEdgeToPadEdgeClearance={0.1} minViaPadDiameter={0.4} minViaHoleDiameter={0.2} minBoardEdgeClearance={0.3}
    schMaxTraceDistance={2} schTraceAutoLabelEnabled routeRemaining={Boolean(routes)}
    isViaInPadAllowed autorouter={routes && routedCopper(routes, nets)}>
    {nets.map(n => <Fragment key={n}><net name={n} isGroundNet={n==="GND"} isPowerNet={supplies.has(n)} /></Fragment>)}
    {pages(parts)}
    {[[4,4],[96,4],[96,76],[4,76]].map(([x,y],i) =>
      <Fragment key={i}>
        <hole name={"H"+(i+1)} diameter={3.2} pcbX={xPos(x)} pcbY={yPos(y)} />
        <keepout shape="circle" layers={[...layers]} radius={3.3} pcbX={xPos(x)} pcbY={yPos(y)} />
      </Fragment>)}
    {parts.filter(p => p.mpn==="1054500101").map(p => <Fragment key={p.ref}>
      {/* Molex 1054500101-SD excludes copper beneath the receptacle mouth. */}
      <keepout name={p.ref+"Mouth"} shape="rect" layers={["top"]} width={7} height={5.65}
        excludeRefs={["."+p.ref]}
        pcbX={xPos(p.x)} pcbY={yPos(p.rot===180 ? 2.825 : 77.175)} />
    </Fragment>)}
    {routes?.vias.map(({x,y,drill,size,net},i) => <Fragment key={i}>
      <via pcbX={xPos(x)} pcbY={yPos(y)} holeDiameter={drill} outerDiameter={size}
        connectsTo={"net."+net} fromLayer="top" toLayer="bottom" tented />
    </Fragment>)}
    {routes && layers.map(l => <Fragment key={l}><copperpour layer={l} connectsTo="net.GND"
      clearance={l==="inner1" || l==="inner2" ? 0.15 : 0.5} boardEdgeMargin={0.35} useThermalReliefs={false} /></Fragment>)}
  </board>
}
