import { passive, type Pad, type Part } from "./model"
import { typec } from "./typec"

// Coordinates in one port's 22 mm strip, with the connector at x=15.
function output(index: number): Part[] {
  const prefix = "C" + index
  const section = "USB-C PD " + index
  const n = (signal: string) => prefix + "_" + signal
  const number = (id: number) => id + (index - 1) * 50
  const parts: Part[] = [typec("J" + number(250), 15, "bottom", prefix, section, n("VBUS"), n("CC1C"), n("CC2C"))]
  function chip(
    ref: string, value: string, mpn: string, lcsc: string, footprint: string,
    x: number, y: number, rot: number, side: "F" | "B", body: [number, number],
    labels: string[], nets: (string | null)[], land: (pin: number) => number[],
  ) {
    const pads: Pad[] = nets.map((net, i) => {
      const [x, y, w, h] = land(i + 1)
      return { id: String(i + 1), label: labels[i], x, y, w, h, net }
    })
    parts.push({ ref, value, mpn, lcsc, footprint, x, y, rot, side, body, pads, section })
  }
  const rValues = {
    "1k": ["0402WGF1001TCE", "C11702"], "10k": ["0402WGF1002TCE", "C25744"],
    "100k": ["0402WGF1003TCE", "C25741"], "15k": ["CRCW040215K0FKED", "C191587"],
    "49.9k": ["0402WGF4992TCE", "C25897"], "1M": ["FRC0402F1004TS", "C2909328"],
    "330R": ["0402WGF3300TCE", "C25104"],
  }
  function r(id: number, value: keyof typeof rValues, x: number, y: number, rot: number, a: string, b: string, side: "F" | "B" = "F") {
    const [mpn, lcsc] = rValues[value]
    parts.push(passive("R" + number(id), value + " 1%", mpn, lcsc, "0402", x, y, rot, a, b, section, side))
  }
  function bypass(id: number, x: number, y: number, rot: number, pos: string, side: "F" | "B") {
    parts.push(passive("C" + number(id), "100nF 16V", "CL05B104KO5NNNC", "C1525", "0402", x, y, rot, pos, "GND", section, side))
  }

  // ST DS13787 table 1 and C3662929 QFN18L lands. 8 and 9 are Kelvin sense inputs.
  chip("U" + number(250), "TCPP02-M18", "TCPP02-M18", "C3662929", "QFN18L-3.5x3.5-P0.5",
    8.25, 68.9, 0, "B", [3.5, 3.5],
    ["EN","CC1","VCC_VCONN","CC2","IANA","GATE","SRC","VBUSc","Isense","GND","CC2c","CBIAS","CC1c","GND","I2C_ADD","SDA","SCL","FLGn","EP"],
    [n("SW"), n("CC1T"), "V5", n("CC2T"), null, n("GATE"), n("SRC"), n("VBUS"), n("ISENSE"),
      "GND", n("CC2C"), n("BIAS"), n("CC1C"), "GND", index === 1 ? "GND" : "V3V3", "PD_SDA", "PD_SCL", n("OC_N"), "GND"],
    p => p <= 5 ? [-1.708, (p-3)*0.5, 0.79, 0.28] :
      p <= 9 ? [(p-7.5)*0.5, 1.708, 0.28, 0.79] :
      p <= 14 ? [1.708, (12-p)*0.5, 0.79, 0.28] :
      p <= 18 ? [(16.5-p)*0.5, -1.708, 0.28, 0.79] : [0,0,2.2,2.2])
  parts.push(passive("C" + number(250), "100nF 50V", "GRM155C71H104KE19D", "C913614", "0402", 5.45, 68.9, 90, n("BIAS"), "GND", section, "B"))
  bypass(251, 11.1, 68.9, 90, "V5", "B")
  r(251, "100k", 11.2, 66.9, 180, n("SW"), "GND", "B")
  r(252, "10k", 8.25, 66.05, 0, n("OC_N"), "V3V3", "B")
  r(253, "1M", 5.6, 62.55, 90, n("GATE"), n("SRC"))
  r(254, "100k", 5.6, 69.85, 270, n("VBUS"), n("SENSE"))
  r(255, "15k", 5.6, 67.7, 270, n("SENSE"), "GND")
  parts.push(passive("C" + number(252), "1nF 50V", "FCC0402B102K500AT", "C5137470", "0402", 5.6, 65.65, 270, n("SENSE"), "GND", section))
  for (const i of [0,1]) {
    const drain = n(i ? "ISENSE" : "RAW")
    chip("Q" + number(250+i), "30V N-MOS", "CSD17577Q3A", "C201632", "VSONP-8-Q3A",
      8.3, 60.45 + i*4.4, i ? 90 : 270, "F", [3.3,3.3],
      ["S","S","S","G","D","D","D","D","D"],
      [n("SRC"),n("SRC"),n("SRC"),n("GATE"),drain,drain,drain,drain,drain],
      p => p <= 4 ? [-1.55,(p-2.5)*0.65,0.6,0.3] :
        p <= 8 ? [1.4575,(6.5-p)*0.65,0.635,0.3] : [0.2525,0,1.775,2.45])
  }
  parts.push(passive("R" + number(250), "10mΩ 1% 1W", "HoLR1206-1W-10mR-1%-75ppm", "C601097", "1206",
    8.3, 69.25, 90, n("ISENSE"), n("VBUS"), section))
  parts.push(passive("C" + number(253), "4.7uF 50V", "CS3216X7R475K500NRI", "C513768", "1206",
    8.7, 74.4, 90, n("VBUS"), "GND", section, "B"))
  chip("D" + number(252), "TVS 22V", "SMAJ22A-13-F", "C134971", "SMA",
    15, 77.45, 0, "B", [4.6,2.8], ["K","A"], [n("VBUS"),"GND"], p => [p === 1 ? -2.05 : 2.05,0,1.5,1.8])

  // TI RKS0020A, SEL high = C (CC1), low = B (CC2).
  chip("U" + number(251), "HD3SS3212I", "HD3SS3212IRKSR", "C544517", "VQFN20-RKS",
    15, 61.5, 90, "F", [2.5,4.5],
    ["RSVD1","OEn","A0p","A0n","GND","VCC","A1p","A1n","SEL","RSVD2","GND","C1n","C1p","C0n","C0p","B1n","B1p","B0n","B0p","GND","EP"],
    [null,"GND",n("TX_P"),n("TX_N"),"GND","V3V3",n("RX_P"),n("RX_N"),n("SEL"),null,"GND",
      n("RX1_N"),n("RX1_P"),n("TX1_AC_N"),n("TX1_AC_P"),n("RX2_N"),n("RX2_P"),n("TX2_AC_N"),n("TX2_AC_P"),"GND","GND"],
    p => p === 1 || p === 20 ? [p === 1 ? -0.25 : 0.25,-2.15,0.25,0.6] :
      p <= 9 ? [-1.15,(p-5.5)*0.5,0.6,0.25] :
      p <= 11 ? [p === 10 ? -0.25 : 0.25,2.15,0.25,0.6] :
      p <= 19 ? [1.15,(15.5-p)*0.5,0.6,0.25] : [0,0,1,3])
  bypass(254,14.75,59.15,180,"V3V3","F")
  r(256,"100k",11.55,61.25,90,n("SEL"),"GND")
  for (const i of [0,1]) {
    for (const k of [0,1]) {
      const polarity = i === k ? "P" : "N"
      const tx = "TX" + (i+1)
      parts.push(passive("C" + number(255+2*i+k), "100nF 16V", "CL05B104KO5NNNC", "C1525", "0402",
        13.95 + i*3.1 + k*0.9, 65.45, 90, n(tx+"_AC_"+polarity), n(tx+"_"+polarity), section))
    }
  }
  const esd = [
    ["TX1",12.75,69.8,0], ["RX2",17.25,69.8,180],
    ["RX1",11.7,66.1,0], ["TX2",18.85,68.7,180], ["D",15,70.15,0],
  ] as const
  esd.forEach(([signal,x,y,rot],i) =>
    chip("D"+number(253+i), "ESD 2ch", "TPD2EUSB30ADRTR", "C94934", "SOT-9-DRT",
      x,y,rot,"F",[1,0.8],["D+","D-","GND"],[n(signal+"_P"),n(signal+"_N"),"GND"],
      p => [p===1 ? -0.35 : p===2 ? 0.35 : 0,p===3 ? -0.5 : 0.5,0.25,0.32]))

  // 1 W VCONN is external. Only the signal and discharge currents traverse the CC switches.
  chip("U"+number(254), "TMUX1136", "TMUX1136DGSR", "C2673301", "VSSOP-10-DGS",
    14.85,62.6,180,"B",[3,3],["SEL1","S1A","GND","S2A","SEL2","D2","S2B","VDD","S1B","D1"],
    [n("ISO1"),n("DCH1"),"GND",n("DCH2"),n("ISO2"),n("CC2T"),n("CC2"),"V5",n("CC1"),n("CC1T")],
    p => [p<=5 ? -2.2 : 2.2,p<=5 ? (p-3)*0.5 : (8-p)*0.5,1.45,0.3])
  bypass(259,18.5,62.6,90,"V5","B")
  for (const i of [0,1]) {
    const v = (signal: string) => n(signal + (i+1))
    const y = 60.7 + i*6.2
    chip("U"+number(252+i), "TPS2553", "TPS2553DBVR", "C55266", "SOT-23-6",
      21.45,y,180,"F",[1.6,2.9],["IN","GND","EN","FAULT_N","ILIM","OUT"],
      ["V5","GND",v("VCONN"),n("OC_N"),v("ILIM"),v("FEED")],
      p => [p <= 3 ? -1.1 : 1.1,p<=3 ? (p-2)*0.95 : (5-p)*0.95,1.15,0.6])
    bypass(260+i,24,y+0.9,0,"V5","F")
    r(257+i,"49.9k",18.95,y-0.1,90,v("ILIM"),"GND")
    r(259+i,"100k",24.2,y-0.8,0,v("VCONN"),"GND")
    chip("D"+number(260+i), "1A ultrafast", "ES1GL", "C2923902", "SOD-123FL",
      21.5,64+i*6.25,0,"F",[2.8,1.8],["K","A"],[n("CC"+(i+1)+"C"),v("FEED")],
      p => [p===1 ? -1.425 : 1.425,0,1.15,1.45])
    r(261+i,"1k",24.55,64+i*6.25,90,v("FEED"),"GND")
    const row = 59.4 + i*6.1
    r(263+i,"1k",10.6,61.6+i*2.15,90,v("DCH"),"GND","B")
    r(265+i,"330R",23.9,row,180,v("VCONN"),v("HOLD"),"B")
    chip("D"+number(262+i), "1N4148WS", "1N4148WS", "C909968", "SOD-323",
      21.15,row,180,"B",[1.7,1.25],["K","A"],[v("ISO"),v("HOLD")],
      p => [p===1 ? -1.05 : 1.05,0,0.75,0.85])
    r(267+i,"1M",20.8,row+1.6,180,v("ISO"),"GND","B")
    parts.push(passive("C"+number(262+i),"10nF 16V","CL05B103KO5NNNC","C318577","0402",23.4,row+1.6,180,v("ISO"),"GND",section,"B"))
    parts.push(passive("C"+number(264+i),"330pF 50V","0402CG331J500NT","C190579","0402",13.45+3.1*i,75.1,i*180,n("CC"+(i+1)+"C"),"GND",section,"B"))
    const led = i ? "LED_PD"+index : "LED_"+prefix
    parts.push(passive("D"+number(250+i),i ? "PD amber" : "Attach green",i ? "XL-1608UYC-06" : "KT-0603G",
      i ? "C965802" : "C12624","0603",21.65+i*2.4,77.4,90,led,v("LED_A"),section))
    r(269+i,"1k",21.65+i*2.4,77.55,90,v("LED_A"),"V3V3","B")
  }
  for (const part of parts) part.x += 22*(index-1)
  return parts
}

export default [...output(1), ...output(2)]
