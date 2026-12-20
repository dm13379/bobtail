import { passive, qfn, type Pad, type Part } from "./model"

const section = "SD reader"
const gnd = "GND"
const io = "GL_VDD33"
const core = "GL_VDD12"
const card = "SD_VCC"
const vbus = "GL_VBUS"
const bypass = (ref: string, x: number, y: number, net: string, rot = 0) =>
  passive(ref, "100nF", "CL05B104KO5NNNC", "C1525", "0402", x, y, rot, net, gnd, section, "B")
const bulk = (ref: string, x: number, y: number, net: string, rot = 0) =>
  passive(ref, "10uF", "CL10A106KP8NNNC", "C19702", "0603", x, y, rot, net, gnd, section, "B")

// Hirose ED3-153736-02. Local y increases towards the card insertion opening.
const socket: Part = {
  ref: "J100", value: "SD / SDHC / SDXC", mpn: "DM1AA-SF-PEJ(82)", lcsc: "C506790",
  footprint: "SD_Hirose_DM1AA_SF_PEJ82", x: 85.6, y: 22.95, rot: 270,
  section, body: [28, 30.5],
  pads: [
    ...[6.075, 3.575, 1.075, -1.425, -3.925, -6.425, -8.85, -10.55, 8.575].map((x, i) => ({
      id: String(i + 1), x, y: -14.95, w: 1.1, h: 2,
      net: ["SD_DAT3", "SD_CMD", gnd, card, "SD_CLK", gnd, "SD_DAT0", "SD_DAT1", "SD_DAT2"][i],
      label: ["DAT3", "CMD", "VSS1", "VDD", "CLK", "VSS2", "DAT0", "DAT1", "DAT2"][i],
    })),
    { id: "CP", label: "CD", x: -13.6, y: -3.55, w: 2, h: 1, net: "SD_CDZ" },
    { id: "WP", label: "WP", x: -13.6, y: 5.4, w: 2, h: 1, net: "SD_WP" },
    { id: "SW", label: "COM", x: -13.6, y: 8, w: 2, h: 1, net: gnd },
    ...[[-14.5, -8.2], [-14.5, 10.45], [14.5, -8.2], [14.5, 10.45]].map(([x, y], i) => ({
      id: "SH" + (i + 1), x, y, w: 2, h: 2, net: gnd,
    })),
    ...[-11.9, 10.5].map((x): Pad => ({
      id: "", x, y: -12.75, w: 1.3, h: 1.3, shape: "circle", drill: 1.3, net: null,
    })),
  ],
}

const reader: Part = {
  ref: "U100", value: "GL3224-OIY04", mpn: "GL3224-OIY04", lcsc: "C157357",
  footprint: "QFN32_5x5_P0.5_EP3", x: 66, y: 30, rot: 270, section, body: [5, 5],
  pads: qfn(32, 0.5, 4.8, 0.25, 0.8, 3, [
    "SD_RX_AC_N", "SD_RX_AC_P", core, "SD_TX_N", "SD_TX_P", "GL_X1", "GL_X2", io,
    "GL_RTERM", "GL_MISO", "GL_MOSI", "GL_SCK", "GL_CS_N", null, vbus, io,
    core, "SD_DAT1", "SD_DAT0", "SD_CLK", "SD_CMD", "SD_DAT3", "SD_DAT2", "GL_VUHSI",
    io, card, gnd, "SD_WP", "SD_CDZ", io, "SD_D_N", "SD_D_P", gnd,
  ], [
    "TXN", "TXP", "AVDD12", "RXN", "RXP", "X1", "X2", "AVDD33",
    "RTERM", "SPI_MISO", "SPI_MOSI", "SPI_CK", "SPI_CS", "LED", "VBUS", "DVDD33",
    "DVDD12", "SD_D1", "SD_D0", "SD_CK", "SD_CM", "SD_D3", "SD_D2", "VUHSI",
    "DVDD33", "SD_VCC", "GND", "SD_WP", "SD_CDZ", "AVDD33", "DM", "DP", "EP",
  ]),
}

const flash: Part = {
  ref: "U101", value: "2Mbit SPI NOR", mpn: "W25X20CLSNIG", lcsc: "C34591",
  footprint: "SOIC8_3.9x4.9_P1.27", x: 78, y: 27.5, rot: 180, side: "B", section,
  body: [3.9, 4.9], note: "Program with Genesys GL3224-OIY04 image",
  pads: ["GL_CS_N", "GL_MISO", io, gnd, "GL_MOSI", "GL_SCK", io, io].map((net, i) => ({
    id: String(i + 1), label: ["CS#", "DO", "WP#", "GND", "DI", "CLK", "HOLD#", "VCC"][i],
    x: i < 4 ? -2.475 : 2.475, y: ((i < 4 ? i : 7 - i) - 1.5) * 1.27,
    w: 1.95, h: 0.6, net, shape: "roundrect",
  })),
}

const supply: Part = {
  ref: "U102", value: "TPS2065", mpn: "TPS2065DBVR", lcsc: "C133792",
  footprint: "SOT-23-5", x: 76, y: 20, side: "B", section, body: [1.6, 2.9],
  pads: [vbus, gnd, "SD_PWR", "SD_PWR", "V5"].map((net, i) => ({
    id: String(i + 1), label: ["OUT", "GND", "OC#", "EN", "IN"][i],
    x: i < 3 ? -1.1375 : 1.1375, y: [-0.95, 0, 0.95, 0.95, -0.95][i],
    w: 1.325, h: 0.6, net, shape: "roundrect",
  })),
}

const crystal: Part = {
  ref: "Y100", value: "25MHz CL12pF", mpn: "XL2EL89COI-111YLC-25M", lcsc: "C5444544",
  footprint: "Crystal_3225_4P", x: 68, y: 36.05, rot: 90, section, body: [3.2, 2.5],
  pads: ["GL_X1", gnd, "GL_X2", gnd].map((net, i) => ({
    id: String(i + 1), x: i === 1 || i === 2 ? 1.1 : -1.1, y: i < 2 ? 0.85 : -0.85,
    w: 1.4, h: 1.2, net, shape: "roundrect",
  })),
}

function protection(ref: string, y: number, nets: [string, string, string, string]): Part {
  return {
    ref, value: "TPD4E1U06", mpn: "TPD4E1U06DCKR", lcsc: "C194628",
    footprint: "SOT-363_SC-70-6", x: 70.7, y, side: "B", section, body: [1.25, 2],
    pads: [nets[0], gnd, nets[1], nets[2], null, nets[3]].map((net, i) => ({
      id: String(i + 1), label: ["D1+", "GND", "D2+", "D2-", "NC", "D1-"][i],
      x: i < 3 ? -0.8375 : 0.8375, y: ((i < 3 ? i : 5 - i) - 1) * 0.65,
      w: 1.025, h: 0.35, net, shape: "roundrect",
    })),
  }
}

export default [
  reader, flash, supply, crystal, socket,
  protection("D100", 17.4, ["SD_DAT2", "SD_CDZ", "SD_CMD", "SD_DAT3"]),
  protection("D101", 30, ["SD_CLK", "SD_WP", "SD_DAT1", "SD_DAT0"]),
  passive("C100", "100nF", "CL05B104KO5NNNC", "C1525", "0402", 64, 34.2, 90, "SD_RX_AC_N", "SD_RX_N", section),
  passive("C101", "100nF", "CL05B104KO5NNNC", "C1525", "0402", 65, 34.2, 90, "SD_RX_AC_P", "SD_RX_P", section),
  passive("R100", "680R 1%", "0402WGF6800TCE", "C25130", "0402", 68.35, 33.35, 0, "GL_RTERM", gnd, section),
  passive("R101", "10k", "0402WGF1002TCE", "C25744", "0402", 75.5, 30.9, 180, "GL_CS_N", io, section, "B"),
  passive("C102", "18pF", "0402CG180J500NT", "C1549", "0402", 66.05, 35.4, 90, "GL_X1", gnd, section),
  passive("C103", "18pF", "0402CG180J500NT", "C1549", "0402", 71.2, 37.7, 0, "GL_X2", gnd, section),
  bypass("C104", 67.7, 31.7, io, 90),
  bypass("C105", 67.7, 28, io, 270),
  bypass("C106", 63.8, 28.1, io, 270),
  bypass("C107", 63.65, 30.4, io, 90),
  bypass("C108", 65.4, 32.6, core, 90),
  bypass("C109", 66.6, 27.8, core, 270),
  passive("C110", "1uF", "CL05A105KA5NQNC", "C52923", "0402", 65.1, 27.8, 270, "GL_VUHSI", gnd, section, "B"),
  bulk("C111", 69.8, 25.9, io, 180),
  bulk("C112", 70.7, 22.9, card, 0),
  bulk("C113", 69.8, 27.5, vbus, 180),
  bypass("C114", 74.4, 17.9, "V5"),
  bypass("C115", 80.4, 30.9, io),
  bypass("C116", 70.7, 24.3, card),
  bypass("C117", 68.95, 28.6, vbus),
] satisfies Part[]
