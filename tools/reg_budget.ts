import parts from "../src/reg"

// 设计采用 kΩ、µH。输出由实际分压阻值决定，效率是假设的母线至负载效率。
function number(ref: string, unit: "k" | "uH") {
  const part = parts.find(p => p.ref === ref)
  if (!part?.value.split(" ")[0].endsWith(unit)) throw Error(`${ref} 缺少 ${unit} 数值`)
  return parseFloat(part.value)
}
const r = (n: number) => number("R" + n, "k")
const voltage = (top: number) => 0.8 * (1 + r(top) / r(top + 1))
const v5 = voltage(461), v12 = voltage(471), v33 = voltage(481)
const vin = 24
const pdWatts = 2 * Math.max(5 * 3, 9 * 3, 15 * 3, 20 * 2.25)
const pdEfficiency = 0.9
const railEfficiency = 0.9
const logicWatts = (v12 * 2 * 0.688 + v33 * 0.6) / 0.8
const inputOhms = (30 + 12.1 + 30.44) / 1000
const ilim = 5.58 * 3 / (r(453) * 1.001)
const pLimit = ilim * (vin - ilim * inputOhms)
const total = r(450) + r(451) + r(452)
console.log("输入开启和过压关断 (V)", 1.2 * total / (r(451) + r(452)), 1.2 * total / r(452))
console.log("限流估计下界 (A)、相应母线可用功率 (W)", ilim, pLimit)
for (const sign of [-1, 1]) {
  const top = r(471) * (1 + sign * 0.001)
  const bottom = r(472) * (1 - sign * 0.001)
  const rail = 0.8 * (1 + sign * 0.01) * (1 + top / bottom) + sign * top * 0.0001
  console.log("U452 25 °C 基准、分压与反馈偏流估计边界 (V)", rail)
}
for (const [n, vo, khz] of [[451, v5, 500], [452, v12, 400], [453, v33, 500]]) {
  const ripple = vo * (1 - vo / vin) * 1000 / (khz * number("L" + n, "uH"))
  console.log(`U${n} 输出 ${vo.toFixed(4)} V，连续导通电感纹波 ${ripple.toFixed(3)} A p-p`)
}
console.log("单口VCONN预留(A)   V5(A)   母线(W)   输入(A)   输入(W)   限流裕量(A)   最低PD效率(%)   插座下限(V)   电阻裕量(mΩ)")
for (const vconn of [0.25, 0.275, 0.33]) {
  const i5 = 2 * 1.5 + 0.65 + 2 * 0.1 + 2 * vconn + 0.01
  const aux = i5 * v5 / railEfficiency + logicWatts
  const p = pdWatts / pdEfficiency + aux
  // (Vin - I × R) × I = P，使用低电流根。
  const i = 2 * p / (vin + Math.sqrt(vin ** 2 - 4 * inputOhms * p))
  const efficiency = 100 * pdWatts / (pLimit - aux)
  const jackMin = p / ilim + ilim * inputOhms
  const spareMilliOhms = 1000 * (vin - jackMin) / ilim
  console.log([vconn, i5, p, i, i * vin, ilim - i, efficiency, jackMin, spareMilliOhms].map(v => v.toFixed(3).padStart(10)).join(""))
}
