import { passive, type Pad, type Part } from "./model"
import { typec } from "./typec"

const section = "Host"

// RNH0030A. The end pads clear their perpendicular neighbours without
// depending on the chamfers in the TI land pattern.
const muxPins: [string, string | null][] = [
  ["CC2", "HOST_CC2"], ["CC1", "HOST_CC1"], ["CURRENT_MODE", null],
  ["PORT", "GND"], ["VBUS_DET", "HOST_VBUS_DET"],
  ["TXp", "HOST_TX_P"], ["TXn", "HOST_TX_N"], ["VCC33", "V3V3"],
  ["RXp", "HOST_RX_P"], ["RXn", "HOST_RX_N"], ["DIR", "HOST_DIR"],
  ["ENn_MUX", "GND"], ["GND", "GND"],
  ["RX1n", "HOST_RX1_N"], ["RX1p", "HOST_RX1_P"],
  ["TX1n", "HOST_TX1_AC_N"], ["TX1p", "HOST_TX1_AC_P"],
  ["RX2n", "HOST_RX2_N"], ["RX2p", "HOST_RX2_P"],
  ["TX2n", "HOST_TX2_AC_N"], ["TX2p", "HOST_TX2_AC_P"],
  ["ADDR", "GND"], ["INT_N", "HOST_ATT_N"], ["VCONN_FAULT_N", null],
  ["SDA", "PD_SDA"], ["SCL", "PD_SCL"], ["ID", null], ["GND", "GND"],
  ["ENn_CC", "GND"], ["VDD5", "V5"], ["EP", "GND"],
]

const mux: Part = {
  ref: "U150", value: "HD3SS3220", mpn: "HD3SS3220IRNHT", lcsc: "C2876685",
  footprint: "WQFN-30_RNH_2.5x4.5_P0.4_EP1.2x3.2", body: [2.5, 4.5],
  x: 46, y: 13.75, rot: 270, section,
  note: "UFP, GPIO straps PORT=0 ADDR=0, I2C 0x47",
  pads: muxPins.map(([label, net], i): Pad => {
    const pad = { id: String(i + 1), label, net }
    if (i === 30) return { ...pad, x: 0, y: 0, w: 1.2, h: 3.2 }
    const j = i % 15
    const corner = j === 0 || j === 9 || j === 10 || j === 14
    const offset = corner ? 0.045 : 0
    const length = corner ? 0.41 : 0.5
    const sign = i < 15 ? 1 : -1
    return j < 10
      ? { ...pad, x: -sign * (1.2 + offset), y: sign * (j - 4.5) * 0.4, w: length, h: 0.25, shape: "roundrect" }
      : { ...pad, x: sign * (j - 12) * 0.4, y: sign * (2.2 + offset), w: 0.25, h: length, shape: "roundrect" }
  }),
}

// DQA pins 6/7/9/10 have no internal connection. Carry each SS line across
// both copper lands. Pins 1/2/4/5 provide the actual shunt protection.
function esd(ref: string, x: number, y: number, side: "F" | "B", nets: string[], through: boolean): Part {
  const signals = [nets[0], nets[1], "GND", nets[2], nets[3]]
  return {
    ref, value: "TPD4E05U06", mpn: "TPD4E05U06DQAR", lcsc: "C138714",
    footprint: "USON-10_DQA_1x2.5_P0.5", body: [1, 2.5],
    x, y, side, rot: side === "F" ? 90 : 270, section,
    pads: Array.from({ length: 10 }, (_, i): Pad => {
      const j = i < 5 ? i : 9 - i
      return {
        id: String(i + 1), x: i < 5 ? -0.4175 : 0.4175, y: (j - 2) * 0.5,
        w: 0.565, h: j === 2 ? 0.4 : 0.25, shape: "roundrect",
        label: j === 2 ? "GND" : i < 5 ? "IO" + (i + 1) : "NC",
        net: i < 5 || through || j === 2 ? signals[j] : null,
      }
    }),
  }
}

const sense: Part = {
  ref: "U151", value: "74LVC1G17", mpn: "74LVC1G17W5-7", lcsc: "C151394",
  footprint: "SOT-25-5", body: [1.6, 2.9], x: 37.7, y: 6.3, rot: 180, section,
  pads: [null, "HOST_VBUS_DIV", "GND", "HOST_DET", "V3V3"].map((net, i): Pad => ({
    id: String(i + 1), label: ["NC", "A", "GND", "Y", "VCC"][i], net,
    x: i < 3 ? -1.1375 : 1.1375, y: (i < 3 ? i - 1 : 7 - 2 * i) * 0.95,
    w: 1.325, h: 0.6, shape: "roundrect",
  })),
}

function decoupling(ref: string, x: number, y: number, rot: number, n1: string, n2: string, side: "F" | "B" = "F") {
  return passive(ref, "100nF 16V", "CL05B104KO5NNNC", "C1525", "0402", x, y, rot, n1, n2, section, side)
}

const host: Part[] = [
  typec("J150", 46, "top", "HOST", section),
  mux, sense,
  esd("D150", 46, 9.35, "F", ["HOST_TX1_P", "HOST_TX1_N", "HOST_RX2_N", "HOST_RX2_P"], true),
  esd("D151", 46, 8.35, "B", ["HOST_TX2_P", "HOST_TX2_N", "HOST_RX1_N", "HOST_RX1_P"], true),
  { ...esd("D152", 45.25, 4.1, "B", ["HOST_D_N", "HOST_D_P", "HOST_CC1", "HOST_CC2"], false), rot: 90 },
  {
    ref: "D153", value: "TVS 6V", mpn: "ESD5Z6.0T1G", lcsc: "C82323", section,
    footprint: "SOD-523", body: [1.2, 0.8], x: 48.4, y: 4.1, side: "B", rot: 180,
    pads: [
      { id: "1", label: "K", x: -0.7, y: 0, w: 0.6, h: 0.7, net: "HOST_VBUS" },
      { id: "2", label: "A", x: 0.7, y: 0, w: 0.6, h: 0.7, net: "GND" },
    ],
  },
  decoupling("C150", 48.35, 11.18, 90, "HOST_TX1_P", "HOST_TX1_AC_P"),
  decoupling("C151", 47.35, 11.18, 90, "HOST_TX1_N", "HOST_TX1_AC_N"),
  decoupling("C152", 44.25, 10.3, 270, "HOST_TX2_P", "HOST_TX2_AC_P", "B"),
  decoupling("C153", 45.25, 10.3, 270, "HOST_TX2_N", "HOST_TX2_AC_N", "B"),
  decoupling("C154", 42.55, 14.15, 270, "V5", "GND"),
  decoupling("C155", 47.45, 15.2, 180, "V3V3", "GND", "B"),
  decoupling("C156", 36.65, 8.55, 0, "V3V3", "GND"),
  passive("R150", "680k 1%", "0402WGF6803TCE", "C4131", "0402", 42.8, 10.4, 0, "HOST_VBUS", "HOST_SENSE_R", section),
  passive("R151", "220k 1%", "0402WGF2203TCE", "C25767", "0402", 42.8, 11.65, 180, "HOST_SENSE_R", "HOST_VBUS_DET", section),
  passive("R152", "22k 1%", "0402WGF2202TCE", "C25768", "0402", 40.3, 5.35, 90, "HOST_VBUS", "HOST_VBUS_DIV", section),
  passive("R153", "100k 1%", "0402WGF1003TCE", "C25741", "0402", 39.1, 3.7, 180, "HOST_VBUS_DIV", "GND", section),
  passive("R154", "200k 1%", "0402WGF2003TCE", "C25764", "0402", 49.85, 14.55, 0, "HOST_DIR", "V3V3", section),
  passive("R155", "200k 1%", "0402WGF2003TCE", "C25764", "0402", 41.05, 12.9, 180, "HOST_ATT_N", "V3V3", section),
  passive("R156", "330R 1%", "0402WGF3300TCE", "C25104", "0402", 53, 3.55, 180, "HOST_LED_A", "V3V3", section),
  passive("LED150", "Green", "XL-1005UGC", "C965793", "0402", 53, 2, 0, "LED_HOST", "HOST_LED_A", section),
]

export default host
