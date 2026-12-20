import type {Part} from "./model"

// SuperSpeed recovery handles lane polarity inversion during training.
// Entries are [reference, physical pin, original net, routed net].
const assignments: [string, string, string, string][] = [
  ["C61", "2", "H12_RX_P", "H12_RX_N"],
  ["C65", "2", "H12_RX_N", "H12_RX_P"],
  ["U2", "50", "H12_TX_P", "H12_TX_N"],
  ["U2", "51", "H12_TX_N", "H12_TX_P"],
]

export function applyPolarity(parts: Part[]) {
  for (const [ref, id, from, to] of assignments) {
    const pad = parts.find(p => p.ref === ref)?.pads.find(p => p.id === id)
    if (!pad || pad.net !== from) throw new Error(`Check the polarity of ${ref}.${id} before rerouting`)
    pad.net = to
  }
}
