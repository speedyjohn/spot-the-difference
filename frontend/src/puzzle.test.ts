import { expect, test } from "vitest";
import { pencilCircle } from "./pencil";
import { clock, hit, pick, swap, type Difference } from "./puzzle";

const pool: Difference[] = [5, 1, 4, 2, 3].map((clarity) => ({
  kind: "removed",
  x: clarity * 100,
  y: 0,
  width: 40,
  height: 20,
  clarity,
  image: "",
}));
const clarities = (differences: Difference[]) => differences.map(({ clarity }) => clarity);

test("the level decides which differences are taken", () => {
  expect(clarities(pick(pool, 2, "easy"))).toEqual([5, 4]);
  expect(clarities(pick(pool, 2, "hard"))).toEqual([2, 1]);
  expect(clarities(pick(pool, 3, "medium"))).toEqual([5, 3, 1]);
  expect(clarities(pick(pool, 1, "medium"))).toEqual([5]);
});

test("there are never more differences than in the pool, and none twice", () => {
  expect(pick(pool, 9, "medium")).toHaveLength(5);
  expect(new Set(pick(pool, 4, "medium")).size).toBe(4);
  expect(pick([], 3, "easy")).toEqual([]);
});

test("swap takes a spare one that is about as clear", () => {
  const picked = pick(pool, 3, "medium");
  expect(clarities(swap(pool, picked, 0))).toEqual([4, 3, 1]);
  expect(swap(picked, picked, 0)).toBe(picked);
});

test("a click counts inside a box and a little around it", () => {
  expect(hit(pool, 120, 10, 0)?.clarity).toBe(1);
  expect(hit(pool, 145, 10, 8)?.clarity).toBe(1);
  expect(hit(pool, 155, 10, 8)).toBeUndefined();
});

test("the nearest box wins", () => {
  expect(hit(pool, 165, 10, 60)?.clarity).toBe(1);
  expect(hit(pool, 175, 10, 60)?.clarity).toBe(2);
});

test("clock", () => {
  expect(clock(5)).toBe("0:05");
  expect(clock(125.9)).toBe("2:05");
});

test("the pencil goes around the whole box", () => {
  const numbers = pencilCircle({ x: 100, y: 50, width: 60, height: 30 }, 5)
    .match(/-?[\d.]+/g)!
    .map(Number);
  const xs = numbers.filter((_, index) => index % 2 === 0);
  const ys = numbers.filter((_, index) => index % 2 === 1);
  expect(Math.min(...xs)).toBeLessThan(100);
  expect(Math.max(...xs)).toBeGreaterThan(160);
  expect(Math.min(...ys)).toBeLessThan(50);
  expect(Math.max(...ys)).toBeGreaterThan(80);
});
