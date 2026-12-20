import type { Pad, Part } from "./model"

// Molex 1054500101, drawing 1054500101-SD. Local view looks down on
// the board with the receptacle mouth toward the bottom edge.
export function typec(
  ref: string, x: number, edge: "top" | "bottom", prefix: string, section: string,
  vbus = `${prefix}_VBUS`, cc1 = `${prefix}_CC1`, cc2 = `${prefix}_CC2`,
): Part {
  const pads: Pad[] = []
  for (const row of ["A", "B"] as const) {
    const a = row === "A"
    const names = [
      "GND", a ? "TX1_P" : "TX2_P", a ? "TX1_N" : "TX2_N", "VBUS",
      a ? "CC1" : "CC2", "D_P", "D_N", a ? "SBU1" : "SBU2", "VBUS",
      a ? "RX2_N" : "RX1_N", a ? "RX2_P" : "RX1_P", "GND",
    ]
    const common: Record<string, string | null> = { GND: "GND", VBUS: vbus, CC1: cc1, CC2: cc2, SBU1: null, SBU2: null }
    names.forEach((label, i) => {
      const wide = !a && (i === 0 || i === 11)
      const dx = a ? (i < 6 ? i - 6 : i - 5) * 0.5
        : wide ? (i === 0 ? 3.1 : -3.1) : 2.75 - i * 0.5
      pads.push({
        id: row + (i + 1), label, x: dx, y: a ? -3.215 : -1.915,
        w: wide ? 1 : 0.3, h: 0.7, shape: "roundrect",
        net: label in common ? common[label] : `${prefix}_${label}`,
      })
    })
  }
  for (const dx of [-4.32, 4.32]) {
    for (const [y, slot] of [[-2.805, 1.6], [2.555, 2.1]]) {
      pads.push({
        id: `SH${pads.length - 23}`, label: "SHIELD", x: dx, y,
        w: 1.1, h: slot + 0.5, drill: 0.6, slot, shape: "oval", net: "GND",
      })
    }
  }
  return {
    ref, value: "USB-C 24P", mpn: "1054500101", lcsc: "C134092",
    footprint: "USB_C_Receptacle_Molex_105450-0101", section, pads,
    x, y: edge === "top" ? 4.325 : 75.675, rot: edge === "top" ? 180 : 0,
    body: [9.2, 8.47], note: "Molex 105450-0101, 24 contacts, four grounded plated slots",
  }
}
