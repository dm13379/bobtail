// Native KiCad assembly layers. The back is mirrored as viewed from below.
import { Resvg } from "@resvg/resvg-js"
import { mkdir } from "node:fs/promises"
import { resolve } from "node:path"

const cli = process.env.KICAD_CLI ?? Bun.which("kicad-cli") ?? "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
const project = resolve(Bun.argv[2] ?? "hardware")
const config = resolve("build", "assembly-theme")
const colors = resolve(config, "10.0", "colors")
await mkdir(colors, { recursive: true })
const fab = "rgb(223, 242, 242)"
const mask = "rgba(241, 184, 94, 0.62)"
const silks = "rgb(112, 253, 215)"
await Bun.write(resolve(colors, "bobtail.json"), JSON.stringify({
  meta: { name: "Bobtail", version: 5 },
  board: { f_fab: fab, b_fab: fab, f_mask: mask, b_mask: mask,
    f_silks: silks, b_silks: silks, edge_cuts: "rgb(159, 201, 202)" },
}))
for (const [layer, face] of [["F", "front"], ["B", "back"]]) {
  const svg = resolve("build", `Bobtail-${face}.svg`)
  const plot = Bun.spawnSync([
    cli, "pcb", "export", "svg", "--mode-single", "--page-size-mode", "2",
    "--layers", `${layer}.Mask,${layer}.Fab,${layer}.SilkS,Edge.Cuts`,
    "--theme", "bobtail", "--exclude-drawing-sheet", ...(face === "back" ? ["--mirror"] : []),
    "-o", svg, resolve(project, "Bobtail.kicad_pcb"),
  ], { env: { ...process.env, KICAD_CONFIG_HOME: config }, stderr: "inherit", stdout: "inherit" })
  if (!plot.success) process.exit(plot.exitCode)
  const drawing = new Resvg(await Bun.file(svg).text(), {
    fitTo: { mode: "width", value: 2400 }, background: "#113038",
  })
  await Bun.write(resolve(project, `Bobtail-${face}.png`), drawing.render().asPng())
}
