import { strict as assert } from "node:assert"
import { Circuit } from "tscircuit"
import type { AnyCircuitElement } from "circuit-json"
import parts, { boardPads } from "../src/parts"
import { renderBoard, type Routing } from "../src/render"

const file = process.argv[2] ?? "hardware/routes.json"
const routes: Routing | undefined = file === "--placement" ? undefined : await Bun.file(file).json()
const circuit = new Circuit()
circuit.add(renderBoard(parts, routes))
await circuit.renderUntilSettled()
const elements = circuit.getCircuitJson()
const ofType = <K extends AnyCircuitElement["type"]>(type: K) =>
  elements.filter((d): d is Extract<AnyCircuitElement,{type: K}> => d.type === type)

// Compare the native TSX rendering in its own coordinate system with the
// physical pin map consumed by KiCad and by the dedicated routing tools.
const nm = (mm: number) => Math.round(mm * 1e6)
const point = (x: number, y: number) => [nm(x),nm(y)].join(",")
const physical = (x: number, y: number) => point(50 + x, 40 - y)
const board = ofType("pcb_board")[0]
assert.deepEqual([board.width,board.height,board.thickness,board.num_layers],[100,80,1.6,4])
const names = new Map(ofType("source_component").map(d => [d.source_component_id,d.name]))
const refs = new Map(ofType("pcb_component").map(d => [d.pcb_component_id,names.get(d.source_component_id!)]))
const nets = new Map(ofType("source_net").map(n => [n.source_net_id,n.name]))
const portNets = new Map<string,string>()
for (const t of ofType("source_trace")) {
  for (const id of t.connected_source_port_ids) {
    const net = nets.get(t.connected_source_net_ids[0])
    assert(net, "Missing source net on " + id)
    if (portNets.has(id)) assert.equal(portNets.get(id),net)
    portNets.set(id,net)
  }
}
const contacts = new Map(ofType("pcb_port").map(d => [d.pcb_port_id,portNets.get(d.source_port_id!) ?? null]))
const symbolRefs = ofType("schematic_component").map(s => names.get(s.source_component_id!))
assert.deepEqual(symbolRefs.sort(),parts.map(p => p.ref).sort())
const pads = [...ofType("pcb_smtpad"),...ofType("pcb_plated_hole"),...ofType("pcb_hole")]
const loc = (ref: string | undefined, xy: string) => [ref,xy].join("@")
const byLocation = new Map(pads.map(p => {
  assert("x" in p && "y" in p,"Unexpected polygonal pad")
  return [loc(refs.get(p.pcb_component_id!), physical(p.x,p.y)),p] as const
}))
assert.equal(pads.length,byLocation.size)
const flat = parts.flatMap(boardPads)
for (const p of flat) {
  const key = loc(p.ref,point(p.x,p.y))
  const d = byLocation.get(key)
  assert(d, "Missing land at " + key)
  byLocation.delete(key)
  const pin = p.ref + "." + p.id
  if (d.type === "pcb_hole") {
    assert.equal(p.id,"",pin)
    assert(d.hole_shape === "circle",pin)
    assert.equal(d.hole_diameter,p.drill,pin)
    continue
  }
  assert.equal(contacts.get(d.pcb_port_id!),p.net,pin)
  if (d.type === "pcb_smtpad" && d.shape === "rect") {
    assert(!p.drill,pin)
    assert.equal(d.layer,p.side==="F" ? "top" : "bottom",pin)
    assert.deepEqual([nm(d.width),nm(d.height)], [nm(p.w),nm(p.h)],pin)
    assert.equal(nm(d.corner_radius ?? 0), nm(p.shape === "roundrect" ? Math.min(p.w,p.h)*0.2 : 0),pin)
  } else {
    assert(d.type === "pcb_plated_hole" && p.drill,pin)
    assert("rect_pad_width" in d || "outer_width" in d || "outer_diameter" in d,pin)
    const width = "rect_pad_width" in d ? d.rect_pad_width : "outer_width" in d ? d.outer_width : d.outer_diameter
    const height = "rect_pad_height" in d ? d.rect_pad_height : "outer_height" in d ? d.outer_height : d.outer_diameter
    const angle = "rect_ccw_rotation" in d ? d.rect_ccw_rotation : "ccw_rotation" in d ? d.ccw_rotation : 0
    const axes = (a:number,b:number) => (angle ?? 0)%180 ? [b,a] : [a,b]
    assert.deepEqual(axes(width,height), [p.w,p.h],pin)
    if ("hole_width" in d) {
      assert.deepEqual(axes(d.hole_width,d.hole_height), p.w>p.h ? [p.slot,p.drill] : [p.drill,p.slot],pin)
    } else assert.equal(d.hole_diameter,p.drill,pin)
  }
}
for (const [x,y] of [[4,4],[96,4],[96,76],[4,76]]) {
  const key = loc(undefined,point(x,y))
  const hole = byLocation.get(key)
  assert(hole?.type==="pcb_hole" && hole.hole_shape==="circle" && hole.hole_diameter===3.2,key)
  byLocation.delete(key)
}
assert.equal(byLocation.size,0)
console.log(symbolRefs.length,"symbols,",flat.length,"lands and holes,",flat.filter(p => p.slot).length,"plated slots,",nets.size,"nets")

// tscircuit uses its pad clearance for via annuli as well. JLC's SMD-to-SMD
// rule is stricter than its copper-to-copper rule, as in Bobtail.kicad_dru.
const smd = ofType("pcb_smtpad").filter(p => p.shape==="rect")
let minimum = Infinity
for (let i=0; i<smd.length; ++i) {
  const a = smd[i]
  for (let j=i+1; j<smd.length; ++j) {
    const b = smd[j]
    if (a.layer!==b.layer) continue
    const ra = contacts.get(a.pcb_port_id!)
    if (ra && ra===contacts.get(b.pcb_port_id!)) continue
    const r = (a.corner_radius ?? 0) + (b.corner_radius ?? 0)
    const dx = Math.abs(a.x-b.x) - (a.width + b.width)/2 + r
    const dy = Math.abs(a.y-b.y) - (a.height + b.height)/2 + r
    const gap = Math.hypot(Math.max(0,dx),Math.max(0,dy)) - r
    assert(nm(gap) >= nm(0.15), a.pcb_smtpad_id+" and "+b.pcb_smtpad_id+": "+gap+" mm")
    minimum = Math.min(minimum,gap)
  }
}
console.log("Minimum different-net SMD gap (mm)",nm(minimum)/1e6)

if (routes) {
  const layers = ["top","inner1","inner2","bottom"]
  const traceNets = new Map(ofType("pcb_trace").map(t => [t.pcb_trace_id,nets.get(t.source_trace_id!)]))
  // A branch may terminate at a pad part-way along a straight run. Prove
  // exact coverage in order, admitting only collinear intermediate contacts.
  const actual = ofType("pcb_trace").flatMap(t => t.route.flatMap((p,i) => {
    const q = t.route[i+1]
    if(p.route_type!=="wire" || q?.route_type!=="wire") return []
    assert.equal(p.layer,q.layer)
    assert.equal(p.width,q.width)
    return [{net:traceNets.get(t.pcb_trace_id),layer:p.layer,width:p.width,
      from:physical(p.x,p.y),x:q.x+50,y:40-q.y}]
  }))
  let k=0
  for (const t of routes.tracks) for(let j=1;j<t.points.length;j++) {
    let [x,y]=t.points[j-1]
    const [ex,ey]=t.points[j]
    while (point(x,y)!==point(ex,ey)) {
      const seg=actual[k++]
      assert.equal(seg.net,t.net)
      assert.equal(seg.layer,layers[t.layer])
      assert.equal(seg.width,t.width)
      assert.equal(seg.from,point(x,y))
      const dx=ex-x, dy=ey-y
      assert(Math.abs(dx*(seg.y-y)-dy*(seg.x-x)) < 1e-8)
      const progress=dx*(seg.x-x)+dy*(seg.y-y)
      assert(progress>0 && progress<=dx*dx+dy*dy+1e-8)
      x=seg.x
      y=seg.y
    }
  }
  assert.equal(k,actual.length)
  const vias = ofType("pcb_via").map(v => {
    assert.deepEqual([...v.layers].sort(), [...layers].sort())
    return [nets.get(v.source_net_id!) ?? traceNets.get(v.pcb_trace_id!),physical(v.x,v.y),v.hole_diameter,v.outer_diameter].join(":")
  })
  assert.deepEqual(vias.sort(),routes.vias.map(v => [v.net,point(v.x,v.y),v.drill,v.size].join(":")).sort())
  console.log(routes.tracks.length,"routed tracks,",actual.length,"segments,",vias.length,"vias")
}
const output = routes ? "hardware/bobtail.circuit.json" : "build/placement.circuit.json"
await Bun.write(output, JSON.stringify(elements))
console.log(output)
const counts = new Map<string,number>()
for (const e of elements) {
  if (/_(error|warning)$/.test(e.type)) counts.set(e.type,(counts.get(e.type) ?? 0)+1)
}
for (const [type,n] of counts) console.log(type,n)
if (routes && [...counts.keys()].some(t => t.endsWith("_error"))) process.exitCode = 1
