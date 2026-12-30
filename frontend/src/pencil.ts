import type { Box } from "./puzzle";

const POINTS = 26;
// A person goes a little further than one full turn.
const TURNS = 1.08;

/** A circle around the box as if drawn by hand. The same box always gets the same circle. */
export function pencilCircle(box: Box, minimum: number): string {
  const centreX = box.x + box.width / 2;
  const centreY = box.y + box.height / 2;
  const radiusX = Math.max(box.width * 0.62, minimum);
  const radiusY = Math.max(box.height * 0.62, minimum);
  const phase = (box.x * 7 + box.y * 13) % 6.28;

  const points = Array.from({ length: POINTS }, (_, index) => {
    const share = index / (POINTS - 1);
    const angle = phase + share * TURNS * 2 * Math.PI;
    const wobble = 0.93 + 0.17 * share + 0.035 * Math.sin(angle * 2 + phase * 3);
    return [centreX + Math.cos(angle) * radiusX * wobble, centreY + Math.sin(angle) * radiusY * wobble];
  });

  let path = `M${points[0]!.map((value) => value.toFixed(1)).join(" ")}`;
  for (let index = 1; index < points.length - 1; index++) {
    const [x, y] = points[index]!;
    const [nextX, nextY] = points[index + 1]!;
    const middle = [(x! + nextX!) / 2, (y! + nextY!) / 2];
    path += `Q${[x!, y!, ...middle].map((value) => value.toFixed(1)).join(" ")}`;
  }
  return path;
}
