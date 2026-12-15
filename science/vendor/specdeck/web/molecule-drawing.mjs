// A rendered occurrence keeps the molecule's atom IDs while replacing its 2D
// artwork and hit positions together. Three-dimensional views use the graph.
export function resolveMoleculeDrawing(molecule, occurrence, representation = occurrence?.representation ?? "2d") {
  return representation === "3d" ? molecule : occurrence?._drawing ?? molecule;
}
