import type {Part} from "./model"

// SuperSpeed recovery handles lane polarity inversion during training.
// Entries are [reference, physical pin, original net, routed net].
const assignments: [string, string, string, string][] = [
  ["C61", "2", "H12_RX_P", "H12_RX_N"],
  ["C65", "2", "H12_RX_N", "H12_RX_P"],
  ["U2", "50", "H12_TX_P", "H12_TX_N"],
  ["U2", "51", "H12_TX_N", "H12_TX_P"],
  ["C150", "2", "HOST_TX1_AC_P", "HOST_TX1_AC_N"],
  ["C151", "2", "HOST_TX1_AC_N", "HOST_TX1_AC_P"],
  ["U150", "6", "HOST_TX_P", "HOST_TX_N"],
  ["U150", "7", "HOST_TX_N", "HOST_TX_P"],
  ["U251", "3", "C1_TX_P", "C1_TX_N"],
  ["U251", "4", "C1_TX_N", "C1_TX_P"],
  ["U251", "12", "C1_RX1_N", "C1_RX1_P"],
  ["U251", "13", "C1_RX1_P", "C1_RX1_N"],
  ["U251", "14", "C1_TX1_AC_N", "C1_TX1_AC_P"],
  ["U251", "15", "C1_TX1_AC_P", "C1_TX1_AC_N"],
  ["U301", "3", "C2_TX_P", "C2_TX_N"],
  ["U301", "4", "C2_TX_N", "C2_TX_P"],
  ["U301", "7", "C2_RX_P", "C2_RX_N"],
  ["U301", "8", "C2_RX_N", "C2_RX_P"],
  ["U301", "12", "C2_RX1_N", "C2_RX1_P"],
  ["U301", "13", "C2_RX1_P", "C2_RX1_N"],
  ["U301", "14", "C2_TX1_AC_N", "C2_TX1_AC_P"],
  ["U301", "15", "C2_TX1_AC_P", "C2_TX1_AC_N"],
]

export function applyPolarity(parts: Part[]) {
  for (const [ref, id, from, to] of assignments) {
    const pad = parts.find(p => p.ref === ref)?.pads.find(p => p.id === id)
    if (!pad || pad.net !== from) throw new Error(`Check the polarity of ${ref}.${id} before rerouting`)
    pad.net = to
  }
}
