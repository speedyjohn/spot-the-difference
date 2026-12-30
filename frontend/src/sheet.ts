import { pencilCircle } from "./pencil";
import { inWords, type Box } from "./puzzle";

const WIDTH = 1240;
const MARGIN = 60;
const GAP = 24;
const ANSWERS_WIDTH = 380;
const INK = "#1a1512";
const BRICK = "#8a2f1b";

/** The puzzle as one page. Wide photos go one under the other, tall ones side by side. */
export function drawSheet(
  original: HTMLCanvasElement,
  changed: HTMLCanvasElement,
  boxes: Box[],
): HTMLCanvasElement {
  const inner = WIDTH - 2 * MARGIN;
  const ratio = original.height / original.width;
  const stacked = ratio < 0.85;
  const width = stacked ? inner : (inner - GAP) / 2;
  const height = width * ratio;
  const top = 150;
  const bottom = top + (stacked ? 2 * height + GAP : height);
  const answersHeight = ANSWERS_WIDTH * ratio;

  const canvas = document.createElement("canvas");
  canvas.width = WIDTH;
  canvas.height = Math.round(bottom + 40 + answersHeight + MARGIN);
  const context = canvas.getContext("2d")!;
  context.fillStyle = "white";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.imageSmoothingQuality = "high";

  context.fillStyle = INK;
  context.font = '700 52px "Zilla Slab"';
  const noun = boxes.length === 1 ? "difference" : "differences";
  context.fillText(`Find ${inWords(boxes.length).toLowerCase()} ${noun}.`, MARGIN, 96);
  context.fillRect(MARGIN, 122, inner, 2);
  context.fillRect(MARGIN, 127, inner, 2);

  context.drawImage(original, MARGIN, top, width, height);
  const right = stacked ? [MARGIN, top + height + GAP] : [MARGIN + width + GAP, top];
  context.drawImage(changed, right[0]!, right[1]!, width, height);

  // The answers are upside down, as in a newspaper.
  context.translate(WIDTH - MARGIN, canvas.height - MARGIN);
  context.rotate(Math.PI);
  const scale = ANSWERS_WIDTH / original.width;
  context.save();
  context.scale(scale, scale);
  context.drawImage(changed, 0, 0);
  for (const [stroke, line] of [["white", 6] as const, [BRICK, 3] as const]) {
    context.strokeStyle = stroke;
    context.lineWidth = line / scale;
    for (const box of boxes) context.stroke(new Path2D(pencilCircle(box, 0.025 * original.width)));
  }
  context.restore();
  context.font = '500 24px "Spectral"';
  context.fillText("Answers", ANSWERS_WIDTH + 20, 22);
  return canvas;
}
