import parts from "./src/parts"
import { renderBoard } from "./src/render"
import routes from "./hardware/routes.json"

export default function Bobtail() {
  return renderBoard(parts, routes)
}
