export type Kind = "removed" | "added" | "moved" | "mirrored" | "resized" | "repainted";
export type Level = "easy" | "medium" | "hard";

export interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

export interface Difference extends Box {
  kind: Kind;
  /** How noticeable it is. */
  clarity: number;
  image: string;
}

export const ANSWERS: Record<Kind, string> = {
  removed: "Something is gone",
  added: "One too many",
  moved: "Moved",
  mirrored: "Turned around",
  resized: "Another size",
  repainted: "Another colour",
};

const WORDS = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten"];

export const inWords = (count: number) => WORDS[count] ?? String(count);

/** Easy takes the clearest differences, hard the faintest, medium some of each. */
export function pick(pool: Difference[], count: number, level: Level): Difference[] {
  const sorted = [...pool].sort((a, b) => b.clarity - a.clarity);
  if (count >= sorted.length) return sorted;
  if (level === "easy") return sorted.slice(0, count);
  if (level === "hard") return sorted.slice(-count);
  const step = (sorted.length - 1) / Math.max(count - 1, 1);
  return Array.from({ length: count }, (_, index) => sorted[Math.round(index * step)]!);
}

/** Puts an unused difference of about the same difficulty in the place of another one. */
export function swap(pool: Difference[], picked: Difference[], index: number): Difference[] {
  const { clarity } = picked[index]!;
  const [spare] = pool
    .filter((difference) => !picked.includes(difference))
    .sort((a, b) => Math.abs(a.clarity - clarity) - Math.abs(b.clarity - clarity));
  return spare ? picked.map((difference, at) => (at === index ? spare : difference)) : picked;
}

/** The difference at a point, or the nearest one within the slack. */
export function hit<T extends Box>(boxes: T[], x: number, y: number, slack: number): T | undefined {
  const distance = (box: Box) =>
    Math.hypot(Math.max(box.x - x, 0, x - box.x - box.width), Math.max(box.y - y, 0, y - box.y - box.height));
  return boxes
    .filter((box) => distance(box) <= slack)
    .sort((a, b) => distance(a) - distance(b) || a.width * a.height - b.width * b.height)[0];
}

export function clock(seconds: number): string {
  return `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;
}
