import { passive, qfn, type Part } from "./model"

const parts: Part[] = []
const pinNames = [
  "DN1_DP", "DN1_DM", "DN1_TXDP", "DN1_TXDM", "VDD12_1", "DN1_RXDP", "DN1_RXDM",
  "DN2_DP", "DN2_DM", "DN2_TXDP", "DN2_TXDM", "VDD12_2", "DN2_RXDP", "DN2_RXDM",
  "VDD12_3", "VDD33_1", "DN3_DP", "DN3_DM", "DN3_TXDP", "DN3_TXDM", "VDD12_4",
  "DN3_RXDP", "DN3_RXDM", "DN4_DP", "DN4_DM", "DN4_TXDP", "DN4_TXDM", "VDD12_5",
  "DN4_RXDP", "DN4_RXDM", "VDD33_2", "PRT_CTL4", "VDD12_6", "PRT_CTL3", "PRT_CTL2",
  "PRT_CTL1", "VBUS_DET", "SMCLK", "SMDAT", "CFG_BC_EN", "CFG_NON_REM", "RESET_N",
  "VDD12_7", "VDD33_3", "UP_DP", "UP_DM", "UP_TXDP", "UP_TXDM", "VDD12_8",
  "UP_RXDP", "UP_RXDM", "ATEST", "XTALO", "XTALI", "VDD33_4", "RBIAS", "VSS",
]

const components = {
  bypass: ["100nF", "CL05B104KO5NNNC", "C1525", "0402"],
  bulk: ["10uF", "CL10A106MQ8NNNC", "C1691", "0603"],
  load: ["18pF", "0402CG180J500NT", "C1549", "0402"],
  bias: ["12k", "0402WGF1202TCE", "C25752", "0402"],
  ten: ["10k", "0402WGF1002TCE", "C25744", "0402"],
  weak: ["200k", "0402WGF2003TCE", "C25764", "0402"],
} as const

for (const [hub, x, y, angle] of [["U1", 46, 26, 0], ["U2", 65, 48, 270]] as const) {
  const second = hub === "U2"
  const section = second ? "U2 USB-A and SD" : "U1 Host and USB-C"
  const [xtali, xtalo, bias, reset, bc, nr] = ["XTALI", "XTALO", "RBIAS", "RESET_N", "BC", "NR"].map(s => hub + "_" + s)
  let c = second ? 41 : 1
  let r = second ? 11 : 1
  function place(p: Part) {
    const [dx, dy] = second ? [p.y, -p.x] : [p.x, p.y]
    parts.push({ ...p, x: x + dx, y: y + dy, rot: ((p.rot ?? 0) + angle) % 360 })
  }
  function add(key: keyof typeof components, dx: number, dy: number, rot: number, n1: string, n2: string, side: "F" | "B" = "F") {
    const [value, mpn, lcsc, size] = components[key]
    const ref = value.endsWith("k") ? "R" + r++ : "C" + c++
    place(passive(ref, value, mpn, lcsc, size, dx, dy, rot, n1, n2, section, side))
  }
  const nets = second ? [
    "A1_D_P", "A1_D_N", "A1_TX_AC_P", "A1_TX_AC_N", "V1V2", "A1_RX_P", "A1_RX_N",
    "A2_D_P", "A2_D_N", "A2_TX_AC_P", "A2_TX_AC_N", "V1V2", "A2_RX_P", "A2_RX_N",
    "V1V2", "V3V3", "V3V3", "V3V3", null, null, "V1V2",
    null, null, "SD_D_P", "SD_D_N", "SD_TX_AC_P", "SD_TX_AC_N", "V1V2",
    "SD_RX_P", "SD_RX_N", "V3V3", "SD_PWR", "V1V2", null, "A2_PWR",
    "A1_PWR", "H12_PWR", "U2_SCL", "U2_SDA", bc, nr, reset,
    "V1V2", "V3V3", "H12_D_P", "H12_D_N", "H12_RX_AC_P", "H12_RX_AC_N", "V1V2",
    "H12_TX_P", "H12_TX_N", "GND", xtalo, xtali, "V3V3", bias, "GND",
  ] : [
    "C1_D_P", "C1_D_N", "C1_TX_P", "C1_TX_N", "V1V2", "C1_RX_P", "C1_RX_N",
    "C2_D_P", "C2_D_N", "C2_TX_P", "C2_TX_N", "V1V2", "C2_RX_P", "C2_RX_N",
    "V1V2", "V3V3", "H12_D_P", "H12_D_N", "H12_TX_AC_P", "H12_TX_AC_N", "V1V2",
    "H12_RX_P", "H12_RX_N", "V3V3", "V3V3", null, null, "V1V2",
    null, null, "V3V3", null, "V1V2", "H12_PWR", "C2_PWR",
    "C1_PWR", "HOST_DET", null, null, bc, nr, reset,
    "V1V2", "V3V3", "HOST_D_P", "HOST_D_N", "HOST_TX_P", "HOST_TX_N", "V1V2",
    "HOST_RX_P", "HOST_RX_N", "GND", xtalo, xtali, "V3V3", bias, "GND",
  ]
  parts.push({
    ref: hub, value: "USB5744", mpn: "USB5744T-I/2G", lcsc: "C626715",
    footprint: "VQFN-56_7x7mm_P0.4_EP4.6", x, y, rot: angle, body: [7, 7], section,
    pads: qfn(56, 0.4, 6.8, 0.25, 0.7, 4.6, nets, pinNames),
  })

  // Microchip DS00002970A, sections 3 and 7. Back-side bypass caps face the pin ring.
  for (const [pin, dx, dy, rot] of [
    [5, -4.1, -1, 0], [12, -4.1, 1.8, 0], [15, -3, 4.1, 270], [16, -1.85, 4.1, 270],
    [21, -0.2, 4.1, 270], [28, 2.6, 4.1, 270], [31, 4.1, 2, 180], [33, 4.1, 0.85, 180],
    [43, 3, -4.1, 90], [44, 1.85, -4.1, 90], [49, 0.2, -4.1, 90], [55, -2.2, -4.1, 90],
  ]) add("bypass", dx, dy, rot, nets[pin - 1]!, "GND", "B")
  add("bulk", 6.0, 1.4, 90, "V1V2", "GND", "B")
  add("bulk", 7.6, 1.4, 90, "V3V3", "GND", "B")
  add("ten", 5.4, -3.8, 0, reset, "V3V3")
  add("bulk", 5.9, -5.3, 0, reset, "GND")
  add("weak", 5.4, -2.5, 0, nr, "GND")
  add(second ? "ten" : "weak", 5.4, -1.3, 0, bc, "GND")
  if (second) {
    add("ten", 7.9, -2.5, 0, "U2_SDA", "V3V3")
    add("ten", 7.9, -1.3, 0, "U2_SCL", "V3V3")
  }
  add("bias", -4.8, -3.7, 180, bias, "GND")
  place({
    ref: second ? "Y2" : "Y1", value: "25MHz 12pF", mpn: "X322525MOB4SI", lcsc: "C9006",
    footprint: "Crystal_SMD_3225-4Pin_3.2x2.5mm", x: -3.85, y: -6.3, body: [3.2, 2.5], section,
    pads: [xtali, "GND", xtalo, "GND"].map((net, i) => ({
      id: String(i + 1), x: i === 0 || i === 3 ? -1.1 : 1.1, y: i < 2 ? 0.85 : -0.85,
      w: 1.4, h: 1.2, net, shape: "roundrect",
    })),
  })
  add("load", -6.7, -6.0, 270, xtali, "GND")
  add("load", -1.3, -7.65, 270, xtalo, "GND")

  // AC coupling is at the connector side of each Type-C mux, and at the transmitter elsewhere.
  for (const [s, d] of [["P", -0.45], ["N", 0.45]] as const) {
    if (second) {
      add("bypass", -5.25, -1.6 + d, 180, "A1_TX_AC_" + s, "A1_TX_" + s)
      add("bypass", -5.25, 1.2 + d, 180, "A2_TX_AC_" + s, "A2_TX_" + s)
      add("bypass", 2 + d, 5.25, 90, "SD_TX_AC_" + s, "SD_TX_" + s)
      add("bypass", 0.8 - d, -5.25, 270, "H12_RX_AC_" + s, "H12_RX_" + s)
    } else {
      add("bypass", -0.8 + d, 5.25, 90, "H12_TX_AC_" + s, "H12_TX_" + s)
    }
  }
}

export default parts
