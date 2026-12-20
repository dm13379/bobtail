import { passive, type Pad, type Part } from "./model"

// TI RYQ0021A, SLVSGA9A p.45. Pins 7–11 run all the way across the package.
function ryq(port: "C1" | "C2"): Pad[] {
  const a = port + "_AGND"
  const pin = (id: number, label: string, net: string | null, x: number, y: number, w: number, h: number): Pad =>
    ({ id: String(id), label, net, x, y, w, h })
  return [
    pin(1, "EN/UVLO", port + "_EN", -2.4, -0.75, 0.6, 0.25),
    pin(2, "MODE", port === "C1" ? "V5" : a, -2.4, -0.25, 0.6, 0.25),
    pin(3, "SCL", "PD_SCL", -2.4, 0.25, 0.6, 0.25),
    pin(4, "SDA", "PD_SDA", -2.4, 0.75, 0.6, 0.25),
    pin(5, "DITH/SYNC", a, -2.04, 1.375, 0.25, 0.65),
    pin(6, "FSW", port + "_FSW", -1.54, 1.4, 0.25, 0.6),
    pin(7, "VIN", "VIN24", -1.04, 0, 0.25, 3.4),
    pin(8, "SW1", port + "_SW1", -0.54, 0, 0.25, 3.4),
    pin(9, "PGND", "GND", 0, 0, 0.33, 3.4),
    pin(10, "SW2", port + "_SW2", 0.54, 0, 0.25, 3.4),
    pin(11, "VOUT", port + "_VOUT", 1.04, 0, 0.25, 3.4),
    pin(12, "ISP", port + "_ISP", 1.54, 1.4, 0.25, 0.6),
    pin(13, "ISN", port + "_ISN", 2.04, 1.375, 0.25, 0.65),
    pin(14, "FB/INT", port + "_FLT_N", 2.4, 0.75, 0.6, 0.25),
    pin(15, "COMP", port + "_COMP", 2.4, 0.25, 0.6, 0.25),
    pin(16, "CDC", null, 2.4, -0.25, 0.6, 0.25),
    pin(17, "AGND", a, 2.4, -0.75, 0.6, 0.25),
    pin(18, "VCC", "V5", 2.04, -1.375, 0.25, 0.65),
    pin(19, "BOOT2", port + "_BOOT2", 1.54, -1.4, 0.25, 0.6),
    pin(20, "BOOT1", port + "_BOOT1", -1.54, -1.4, 0.25, 0.6),
    pin(21, "EXTVCC", a, -2.04, -1.375, 0.25, 0.65),
  ]
}

function supply(port: "C1" | "C2", base: number, x: number): Part[] {
  const section = port + " · TPS55289"
  const a = port + "_AGND"
  const out = port + "_VOUT"
  const raw = port + "_RAW"
  const parts: Part[] = [
    {
      ref: "U" + base, value: "TPS55289", mpn: "TPS55289RYQR", lcsc: "C5942077",
      footprint: "RYQ0021A", x, y: 48.5, section, body: [5, 3], pads: ryq(port),
      note: port === "C1" ? "MODE=V5, 0x74" : "MODE=AGND, 0x75",
    },
    {
      ref: "L" + base, value: "4.7uH", mpn: "XAL7070-472MEC", lcsc: "C3911513",
      footprint: "XAL7070", x, y: 41.9, section, body: [7.2, 7.5],
      note: "Line mark toward SW1",
      pads: [
        { id: "1", x: -2.41, y: 0, w: 1.92, h: 6.5, net: port + "_SW1" },
        { id: "2", x: 2.41, y: 0, w: 1.92, h: 6.5, net: port + "_SW2" },
      ],
    },
    passive("R" + base, "10mΩ 1W", "HoLR1206-1W-10mR-1%-75ppm", "C601097", "1206", x+7, 55.1, 0, out, raw, section),
    passive("R" + (base+1), "49.9k", "0402WGF4992TCE", "C25897", "0402", x-3, 50.85, 180, port+"_FSW", a, section),
    passive("R" + (base+2), "10k", "0402WGF1002TCE", "C25744", "0402", x-4.1, 47.75, 180, port+"_EN", a, section),
    passive("R" + (base+3), "10k", "0402WGF1002TCE", "C25744", "0402", x+4.4, 50.1, 0, port+"_FLT_N", "V3V3", section),
    passive("R" + (base+4), "20k", "0402WGF2002TCE", "C25765", "0402", x+4.1, 49.05, 0, port+"_COMP", port+"_CZ", section),
    passive("R" + (base+5), "0Ω", "0402WGF0000TCE", "C17168", "0402", x+7.05, 46.7, 0, "GND", a, section),
    passive("R" + (base+6), "10Ω", "0402WGF100JTCE", "C25077", "0402", x+5.5375, 52.85, 90, port+"_ISP", out, section),
    passive("R" + (base+7), "10Ω", "0402WGF100JTCE", "C25077", "0402", x+8.4625, 52.85, 90, port+"_ISN", raw, section),
    passive("C" + base, "100nF 50V", "GRM155C71H104KE19D", "C913614", "0402", x-1, 50.85, 0, "VIN24", "GND", section),
    passive("C" + (base+1), "100nF 50V", "GRM155C71H104KE19D", "C913614", "0402", x+1, 50.85, 180, out, "GND", section),
    passive("C" + (base+2), "100nF 50V", "GRM155C71H104KE19D", "C913614", "0402", x-1.04, 46.2, 0, port+"_BOOT1", port+"_SW1", section),
    passive("C" + (base+3), "100nF 50V", "GRM155C71H104KE19D", "C913614", "0402", x+1.04, 46.2, 180, port+"_BOOT2", port+"_SW2", section),
    passive("C" + (base+4), "10uF 25V", "GRM21BC81E106KE51L", "C417144", "0805", x+4.4, 46.7, 0, "V5", "GND", section),
    passive("C" + (base+5), "22pF", "FCC0402N220J500AT", "C5137569", "0402", x+4.1, 48, 0, port+"_COMP", a, section),
    passive("C" + (base+6), "10nF", "CL05B103KO5NNNC", "C318577", "0402", x+6.1, 49.05, 0, port+"_CZ", a, section),
    passive("C" + (base+7), "220nF", "CL05A224KA5NNNC", "C47129", "0402", x+2.77, 50.85, 0, port+"_ISP", port+"_ISN", section),
  ]

  // Mirror the ceramic banks through the board, keeping the PGND via corridor clear.
  for (const side of ["F", "B"] as const) {
    for (const row of [0, 1]) {
      const n = base + (side === "F" ? 8 : 10) + row
      parts.push(
        passive("C" + n, "10uF 50V", "GCM31CD71H106KE36L", "C5119295", "1206", x-2.35,
          52.55 + row*2.7, side === "F" ? 0 : 180, "VIN24", "GND", section, side),
        {
          ref: "C" + (n+4), value: "22uF 25V", mpn: "HGC1210R5226K250NSVK", lcsc: "C7472978",
          footprint: "1210", x: x+2.35, y: 52.72 + row*2.9, rot: side === "F" ? 180 : 0,
          section, side, body: [3.2, 2.5],
          pads: [
            { id: "1", x: -1.475, y: 0, w: 1.15, h: 2.7, net: out, shape: "roundrect" },
            { id: "2", x: 1.475, y: 0, w: 1.15, h: 2.7, net: "GND", shape: "roundrect" },
          ],
        },
      )
    }
  }
  return parts
}

export default [...supply("C1", 350, 10.55), ...supply("C2", 400, 31.05)]
