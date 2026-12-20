import { passive, type Pad, type Part } from "./model"

const parts: Part[] = []

for (const [i, x] of [61, 83].entries()) {
  const port = `A${i + 1}`
  const section = `USB-A ${i + 1}`
  const vbus = `${port}_VBUS`
  const sw = `${port}_SW`
  const enable = `${port}_PWR`
  const ilim = `${port}_ILIM`
  const led = `LED_${port}`
  const anode = `${port}_ANODE`

  // XKB C2880594. The rear row runs 9 to 5 from left to right with the opening facing +Y.
  const contacts = [
    vbus, `${port}_D_N`, `${port}_D_P`, "GND",
    `${port}_RX_N`, `${port}_RX_P`, "GND", `${port}_TX_N`, `${port}_TX_P`,
  ]
  const names = ["VBUS", "D-", "D+", "GND", "SSRX-", "SSRX+", "DRAIN", "SSTX-", "SSTX+"]
  const pins: Pad[] = [-3.5, -1, 1, 3.5, 4, 2, 0, -2, -4].map((dx, k) => ({
    id: String(k + 1), label: names[k], net: contacts[k], x: dx, y: k < 4 ? -4.9 : -6.4,
    w: 1.3, h: 1.3, drill: 0.7, shape: "circle",
  }))
  for (const [k, dx] of [-6.4, 6.4, 6.4, -6.4].entries()) {
    pins.push({
      id: String(10 + k), label: `SH${k + 1}`, net: "GND", x: dx, y: k < 2 ? -5.4 : 1.2,
      w: 1.3, h: k < 2 ? 2.7 : 2.4, drill: 0.7, slot: k < 2 ? 2.3 : 1.8, shape: "oval",
    })
  }
  parts.push({
    ref: `J${200 + i}`, value: `${port} USB 3.0 CDP`, mpn: "U231-091N-3BLRC11",
    lcsc: "C2880594", footprint: "XKB_U231-091N-3BLRC11", x, y: 73.75,
    body: [14.5, 13.7], section, pads: pins,
  })

  // TPD2EUSB30A has two identical shunt channels. Place the GND pin toward the socket.
  for (const [k, pair] of ["TX", "D", "RX"].entries()) {
    const pn = pair === "D" ? ["P", "N"] : ["N", "P"]
    parts.push({
      ref: `D${200 + i * 3 + k}`, value: "TPD2EUSB30A", mpn: "TPD2EUSB30ADRTR",
      lcsc: "C94934", footprint: "TI_DRT-3", x: x + (k - 1) * 3, y: 64.9,
      rot: 180, body: [1, 0.8], section,
      pads: [-0.35, 0.35, 0].map((dx, n) => ({
        id: String(n + 1), label: ["IO1", "IO2", "GND"][n],
        net: n === 2 ? "GND" : `${port}_${pair}_${pn[n]}`,
        x: dx, y: n === 2 ? -0.425 : 0.425, w: 0.3, h: 0.3,
      })),
    })
  }
  const switchNets = ["GND", "V5", "V5", enable, ilim, sw, sw, enable]
  const senseNets = ["GND", "GND", "V3V3", sw, vbus, `${port}_SENSE`]
  parts.push(
    {
      ref: `U${200 + i}`, value: "TPS2557", mpn: "TPS2557DRBR", lcsc: "C130056",
      footprint: "TI_DRB0008B", x: x - 8.3, y: 61.8, rot: 180, side: "B",
      section, body: [3, 3],
      pads: [
        ...switchNets.map((net, k) => ({
          id: String(k + 1), net, label: ["GND", "IN1", "IN2", "EN", "ILIM", "OUT1", "OUT2", "FAULT_N"][k],
          x: k < 4 ? -1.4 : 1.4, y: (k < 4 ? k - 1.5 : 5.5 - k) * 0.65, w: 0.6, h: 0.3,
        })),
        { id: "9", net: "GND", label: "EP", x: 0, y: 0, w: 1.65, h: 2.4 },
      ],
    },
    passive(`R${200 + i}`, "61.9k 1%", "FRC0402F6192TS", "C2933106", "0402",
      x - 5.3, 60.75, 180, ilim, "GND", section, "B"),
    passive(`R${202 + i}`, "10mΩ 1% 0.5W", "RLM10FTSMR010", "C163089", "0805",
      x - 4.8, 62.4, 180, sw, vbus, section, "B"),
    passive(`R${206 + i}`, "1k 1%", "0402WGF1001TCE", "C11702", "0402",
      x - 6.8, 64.1, 0, sw, "GND", section, "B"),
    {
      ref: `U${202 + i}`, value: "INA190A4", mpn: "INA190A4IDCKR", lcsc: "C2060471",
      footprint: "TI_DCK0006A", x: x - 4.48, y: 64.88, rot: 90, side: "B",
      section, body: [1.25, 2],
      pads: senseNets.map((net, k) => ({
        id: String(k + 1), net, label: ["REF", "GND", "VS", "IN+", "IN-", "OUT"][k],
        x: k < 3 ? -1.1 : 1.1, y: (k < 3 ? k - 1 : 4 - k) * 0.65, w: 0.9, h: 0.4,
      })),
    },
    passive(`C${200 + i}`, "100nF 16V", "CL05B104KO5NNNC", "C1525", "0402",
      x - 9.35, 63.95, 180, "V5", "GND", section, "B"),
    passive(`C${204 + i}`, "22µF 25V", "CL21A226MAQNNNE", "C45783", "0805",
      x - 8.95, 65.5, 180, "V5", "GND", section, "B"),
    passive(`C${206 + i}`, "100nF 16V", "CL05B104KO5NNNC", "C1525", "0402",
      x - 6.55, 65.8, 0, "V3V3", "GND", section, "B"),
    passive(`C${208 + i}`, "100nF 16V", "CL05B104KO5NNNC", "C1525", "0402",
      x - 1.8, 70.4, 180, vbus, "GND", section, "B"),
    {
      ref: `C${202 + i}`, value: "220µF 10V", mpn: "RVT1A221M0605", lcsc: "C72494",
      footprint: "CP_Elec_6.3x5.4", x: x - 0.5, y: 74.4, side: "B", rot: 180,
      section, body: [6.6, 6.6], pads: [
        { id: "1", label: "+", net: vbus, x: -2.8, y: 0, w: 3.5, h: 1.6, shape: "roundrect" },
        { id: "2", label: "-", net: "GND", x: 2.8, y: 0, w: 3.5, h: 1.6, shape: "roundrect" },
      ],
    },
    {
      ref: `D${206 + i}`, value: "ESD5Z6.0", mpn: "ESD5Z6.0T1G", lcsc: "C82323",
      footprint: "SOD-523", x: x - 4.25, y: 70.4, side: "B", section, body: [1.2, 0.8],
      pads: [
        { id: "1", label: "K", net: vbus, x: -0.7, y: 0, w: 0.6, h: 0.7 },
        { id: "2", label: "A", net: "GND", x: 0.7, y: 0, w: 0.6, h: 0.7 },
      ],
    },
    passive(`R${204 + i}`, "330Ω 1%", "0402WGF3300TCE", "C25104", "0402",
      x + 8.8, 71.2, 90, "V3V3", anode, section),
    passive(`LED${200 + i}`, "Green", "KT-0603G", "C12624", "0603",
      x + 8.8, 77.2, 90, led, anode, section),
  )
}

export default parts
