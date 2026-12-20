import { passive, qfn, type Pad, type Part } from "./model"

const input = "DC input"
const seq = "Rail sequencing"
const parts: Part[] = [
  {
    ref: "J450", value: "24V 6A IN", mpn: "PJ-063AH", lcsc: "C22434582",
    footprint: "BarrelJack_CUI_PJ-063AH_Horizontal", section: input, x: 14, y: 6.1, rot: 180,
    body: [10, 13], note: "24 V / 8 A, centre positive, 2 mm centre pin",
    pads: [
      { id: "1", label: "TIP+", x: 0, y: -5.5, w: 4, h: 2, drill: 1, slot: 3, net: "JACK24" },
      { id: "2", label: "SLEEVE", x: 0, y: 0.5, w: 3.3, h: 2, drill: 1, slot: 2.3, shape: "oval", net: "GND" },
      { id: "3", label: "SH1", x: -4.5, y: 1.5, w: 2, h: 3.5, drill: 1, slot: 2.5, shape: "oval", net: "GND" },
      { id: "4", label: "SH2", x: 4.5, y: 1.5, w: 2, h: 3.5, drill: 1, slot: 2.5, shape: "oval", net: "GND" },
      { id: "", x: 0, y: 3.5, w: 1.6, h: 1.6, drill: 1.6, shape: "circle", net: null },
    ],
  },
  {
    ref: "D450", value: "26V bidir TVS", mpn: "SMBJ26CA", lcsc: "C384907",
    footprint: "SMB", section: input, body: [4.6, 3.8], x: 11.6, y: 15, side: "B",
    pads: [
      { id: "1", x: -2.15, y: 0, w: 2.5, h: 2.3, net: "JACK24" },
      { id: "2", x: 2.15, y: 0, w: 2.5, h: 2.3, net: "GND" },
    ],
  },
  {
    ref: "Q450", value: "100V N-FET", mpn: "CSD19537Q3", lcsc: "C478469",
    footprint: "SON-8_3.3x3.3_P0.65", section: input, body: [3.3, 3.3], x: 21.8, y: 10.3, rot: 90,
    note: "Drain pins 5 to 8 and thermal pad share a single land",
    pads: [
      ...[1, 2, 3, 4].map(i => ({
        id: String(i), label: i === 4 ? "G" : "S" + i, net: i === 4 ? "EF_GATE" : "JACK24",
        x: (i - 2.5) * 0.65, y: 1.435, w: 0.5, h: 0.63,
      })),
      { id: "5", label: "D5-8/EP", net: "EF_IN", x: 0, y: -0.595, w: 2.45, h: 2.31 },
    ],
  },
  {
    ref: "Q451", value: "BSS138", mpn: "BSS138LT1G", lcsc: "C82045",
    footprint: "SOT-23", section: input, x: 21.8, y: 14.5, body: [1.4, 3.04], rot: 270,
    pads: [
      { id: "1", label: "G", x: -0.9375, y: -0.95, w: 1.475, h: 0.6, net: "EF_DRV" },
      { id: "2", label: "S", x: -0.9375, y: 0.95, w: 1.475, h: 0.6, net: "JACK24" },
      { id: "3", label: "D", x: 0.9375, y: 0, w: 1.475, h: 0.6, net: "EF_GATE" },
    ],
  },
  {
    ref: "U450", value: "TPS26630", mpn: "TPS26630RGER", lcsc: "C1850276",
    footprint: "RGE-24_4x4_P0.5", section: input, body: [4, 4], x: 26.9, y: 11.3,
    pads: qfn(24, 0.5, 3.825, 0.25, 0.58, 2.7,
      ["EF_IN", "EF_IN", "EF_GATE", "EF_DRV", "JACK24", "EF_UV",
       "EF_OV", "GND", "EF_SLEW", "EF_LIMIT", null, null,
       null, null, "EF_PGTH", "BUCK_EN", "VIN24", "VIN24",
       null, null, null, null, null, null, "GND"],
      ["IN1", "IN2", "B_GATE", "DRV", "IN_SYS", "UVLO", "OVP", "GND", "dVdT",
       "ILIM", "MODE", "SHDN_N", "IMON", "FLT_N", "PGTH", "PGOOD", "OUT1", "OUT2",
       "NC19", "NC20", "NC21", "NC22", "NC23", "NC24", "EP"]),
    note: "MODE open for latched protection, SHDN internally pulled up",
  },
  passive("C450", "1uF 50V", "AC0805KKX7R9BB105", "C726584", "0805", 16.8, 14.2, 0, "JACK24", "GND", input),
  passive("C451", "100nF 50V", "CL10B104KB8WPNC", "C307348", "0603", 30.65, 10.35, 90, "VIN24", "GND", input),
  {
    ref: "C452", value: "100uF 35V", mpn: "EEHZA1V101P", lcsc: "C454289",
    footprint: "CP_Elec_8x10.5", section: input, body: [8.3, 8.3], x: 4.6, y: 13.55, rot: 270,
    pads: [
      { id: "1", label: "+", x: -3.7, y: 0, w: 4.4, h: 2.5, net: "VIN24" },
      { id: "2", label: "-", x: 3.7, y: 0, w: 4.4, h: 2.5, net: "GND" },
    ],
  },
  passive("C453", "22nF 16V", "CC0402KRX7R7BB223", "C107017", "0402", 25.85, 14.85, 90, "EF_SLEW", "GND", input),
  passive("R450", "430k", "0402WGF4303TCE", "C25786", "0402", 23.1, 10.6, 180, "JACK24", "EF_UV", input, "B"),
  passive("R451", "6.2k", "0402WGF6201TCE", "C25915", "0402", 23.1, 11.8, 0, "EF_UV", "EF_OV", input, "B"),
  passive("R452", "20.5k", "RTT022052FTH", "C102880", "0402", 23.1, 13, 180, "EF_OV", "GND", input, "B"),
  passive("R453", "3.01k 0.1%", "PTFR0402B3K01N9", "C2692979", "0402", 27.1, 14.85, 90, "EF_LIMIT", "GND", input),
  passive("R454", "150k", "0402WGF1503TCE", "C25755", "0402", 30.65, 12.65, 180, "VIN24", "EF_PGTH", input),
  passive("R455", "10k", "RC0402FR-7W10KL", "C851848", "0402", 30.65, 13.85, 0, "EF_PGTH", "GND", input),
  passive("R456", "100k", "AT0402BRD07100KL", "C850764", "0402", 30.2, 10.7, 0, "VIN24", "BUCK_EN", seq, "B"),
  passive("R457", "10k", "RC0402FR-7W10KL", "C851848", "0402", 30.2, 11.9, 180, "BUCK_EN", "GND", seq, "B"),
  passive("R458", "68k", "0402WGF6802TCE", "C36871", "0402", 13.3, 25.7, 180, "V5", "PG_5_12", seq, "B"),
  passive("R460", "2.2k", "RCC04022K20FKED", "C6966193", "0402", 13.3, 24.5, 0, "PG_5_12", "EN_33", seq, "B"),
  passive("C454", "220nF 25V", "GRM188R71E224KA88J", "C2176760", "0603", 13.38, 22.7, 90, "EN_33", "GND", seq, "B"),
  passive("R459", "2.2k", "RCC04022K20FKED", "C6966193", "0402", 30, 2, 180, "V5", "PWR_A", seq),
  passive("LED450", "Power green", "19-217/G7C-AN1P2/6T", "C2986030", "0603", 27, 2, 0, "GND", "PWR_A", seq),
]

const rails = [
  { n: 451, v: "V5", sw: "SW5V", x: 12, side: "F", l: "4R7", code: "C408447",
    upper: ["90.9k", "RT0402BRE0790K9L", "C853429"], lower: ["16.9k", "PTFR0402B16K9N9", "C2693057"] },
  { n: 452, v: "V1V2", sw: "SW12", x: 27.8, side: "F", l: "2R2", code: "C408445",
    upper: ["49.9k", "PTFR0402B49K9N9", "C2692755"], lower: ["100k", "AT0402BRD07100KL", "C850764"] },
  { n: 453, v: "V3V3", sw: "SW33", x: 16, side: "B", l: "3R3", code: "C408446",
    upper: ["75k", "AR02BTC7502", "C319479"], lower: ["24k", "PTFR0402B24K0P9", "C5382586"] },
] as const

for (const { n, v, sw, side, x, l, code, upper, lower } of rails) {
  const y = 24.4
  const X = (dx: number) => x + (side === "B" ? -dx : dx)
  const pin1Up = side === "B" ? 270 : 90
  const section = "Buck " + v
  const boot = v + "_BOOT"
  const fb = v + "_FB"
  const ff = v + "_FF"
  const rt = v === "V1V2" ? "RT_12" : null
  const pg = v === "V3V3" ? null : "PG_5_12"
  const en = v === "V3V3" ? "EN_33" : "BUCK_EN"
  const pins = [sw, sw, sw, boot, pg, rt, fb, "GND", en, "VIN24", "VIN24", "VIN24"]
  const labels = ["SW1", "SW2", "SW3", "BOOT", "PG", "RT", "FB", "AGND", "EN", "VIN3", "VIN2", "VIN1"]
  const pads: Pad[] = pins.map((net, i) => ({
    id: String(i + 1), net, label: labels[i], w: 0.62, h: 0.25,
    x: i < 6 ? -1.39 : 1.39, y: (Math.min(i, 11 - i) - 2.5) * 0.5,
  }))
  pads.push({ id: "13", label: "EP", x: 0, y: 0, w: 1.3, h: 2.5, net: "GND" })
  const a = 460 + (n - 451) * 10
  parts.push(
    {
      ref: "U" + n, value: "LMR51450", mpn: "LMR51450SDRRR", lcsc: "C6890985",
      footprint: "DRR-12_3x3_P0.5", section, x, y, side, body: [3, 3], pads,
    },
    {
      ref: "L" + n, value: l.replace("R", ".") + "uH", mpn: "MWSA0603S-" + l + "MT", lcsc: code,
      footprint: "MWSA0603S", section, body: [7, 6.6], x: X(-6.9), y: 23.4, side, rot: 180,
      pads: [
        { id: "1", x: -3.025, y: 0, w: 2.35, h: 3.5, net: sw },
        { id: "2", x: 3.025, y: 0, w: 2.35, h: 3.5, net: v },
      ],
    },
    passive("C" + a, "100nF 16V", "FN15X104K160PNG", "C328914", "0402", X(-2.2), y, pin1Up, sw, boot, section, side),
    passive("C" + (a + 1), "100nF 50V", "CL10B104KB8WPNC", "C307348", "0603", X(0.7), 22.2, 180, "VIN24", "GND", section, side),
    passive("C" + (a + 2), "4.7uF 50V", "CS3216X7R475K500NRI", "C513768", "1206", X(0.7), 20.35, 180, "VIN24", "GND", section, side),
    passive("C" + (a + 3), "4.7uF 50V", "CS3216X7R475K500NRI", "C513768", "1206", X(0.7), 18.15, 180, "VIN24", "GND", section, side),
    passive("R" + (a + 1), upper[0] + " 0.1%", upper[1], upper[2], "0402", X(1), 27.95, 0, v, fb, section, side),
    passive("R" + (a + 2), lower[0] + " 0.1%", lower[1], lower[2], "0402", X(1), 26.85, 180, fb, "GND", section, side),
    passive("R" + (a + 3), "1k", "RT0402BRE071KL", "C513664", "0402", X(-1), 29.05, 0, v, ff, section, side),
    passive("C" + (a + 4), "33pF C0G", "FCC0402N330J500AT", "C5137486", "0402", X(1), 29.05, 0, ff, fb, section, side),
  )
  if (rt) parts.push(passive("R474", "39.2k", "CR0402FF3922G", "C100409", "0402", X(-1.3), 26.85, 0, rt, "GND", section, side))
  for (let i = 0; i < 3; i++) {
    parts.push({
      ref: "C" + (a + 5 + i), value: "47uF 16V X5R", mpn: "1210X476K160NT", lcsc: "C5439216",
      footprint: "1210", section, body: [3.2, 2.5], x: X(-9.85 + i * 3.1), y: 29.75, side, rot: pin1Up,
      pads: [
        { id: "1", x: -1.475, y: 0, w: 1.15, h: 2.7, net: v },
        { id: "2", x: 1.475, y: 0, w: 1.15, h: 2.7, net: "GND" },
      ],
    })
  }
}

export default parts
