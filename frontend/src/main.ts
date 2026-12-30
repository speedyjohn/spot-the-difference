import "@fontsource/libre-franklin/500.css";
import "@fontsource/spectral/400.css";
import "@fontsource/spectral/500.css";
import "@fontsource/zilla-slab/700.css";
import "./style.css";
import { makePuzzle, type Puzzle } from "./api";
import { loadImage, shrink, toBlob } from "./photo";
import { Pictures } from "./pictures";
import { ANSWERS, clock, hit, inWords, pick, swap, type Difference, type Level } from "./puzzle";
import { drawSheet } from "./sheet";

const EXAMPLES = ["house", "street", "barn", "race", "lighthouse"];
const LEVELS = ["easy", "medium", "hard"];
const MAX_COUNT = 10;
const NOTHING_TO_CHANGE =
  "Nothing in this photo can be changed without a trace. Try one with more separate things in it.";

const byId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

const pictures = new Pictures([...document.querySelectorAll<HTMLElement>(".view")]);
const count = byId<HTMLInputElement>("count");
const level = byId<HTMLSelectElement>("level");
const mono = byId<HTMLInputElement>("mono");
const file = byId<HTMLInputElement>("file");

let photo: Blob | undefined;
let example: string | undefined;
let seed = 8;
let wanted = 7;
let puzzle: Puzzle | undefined;
let original: HTMLImageElement;
let patches = new Map<Difference, HTMLImageElement>();
let picked: Difference[] = [];
let found: Difference[] = [];
let revealed = false;
let misses = 0;
let started = 0;
let finished = 0;
let request = new AbortController();

const isOver = () => revealed || (picked.length > 0 && found.length === picked.length);

async function load(): Promise<void> {
  if (!photo) return;
  request.abort();
  request = new AbortController();
  const { signal } = request;
  say("");
  setBusy(true);
  try {
    const next = await makePuzzle(photo, seed, mono.checked, signal);
    const images = await Promise.all(
      [next.original, ...next.differences.map(({ image }) => image)].map(loadImage),
    );
    if (signal.aborted) return;
    puzzle = next;
    original = images[0]!;
    patches = new Map(next.differences.map((difference, index) => [difference, images[index + 1]!]));
    pictures.setSize(next.width, next.height);
    byId("pictures").classList.toggle("tall", next.width / next.height < 0.85);
    setBusy(false);
    choose();
    rememberInUrl();
  } catch (error) {
    if (signal.aborted) return;
    setBusy(false);
    say(error instanceof Error ? error.message : String(error));
    // The previous puzzle is still there, with everything that was found.
    setRevealed(revealed && picked.length > 0);
  }
}

/** Takes differences from the pool. It needs no server, so the controls answer at once. */
function choose(): void {
  if (!puzzle) return;
  const available = Math.min(puzzle.differences.length, MAX_COUNT);
  count.max = String(Math.max(available, 1));
  count.value = String(Math.min(wanted, available));
  count.disabled = available < 2;
  byId("count-value").textContent = String(Math.min(wanted, available));
  say(available ? "" : NOTHING_TO_CHANGE);
  start(pick(puzzle.differences, Math.min(wanted, available), level.value as Level));
}

function start(differences: Difference[]): void {
  picked = differences;
  found = [];
  misses = 0;
  started = Date.now();
  finished = 0;
  pictures.clear();
  drawPictures();
  setRevealed(false);
}

function drawPictures(): void {
  const [left, right] = pictures.canvases.map((canvas) => canvas.getContext("2d")!);
  left!.drawImage(original, 0, 0);
  right!.drawImage(original, 0, 0);
  for (const difference of picked) right!.drawImage(patches.get(difference)!, difference.x, difference.y);
}

function guess(x: number, y: number, slack: number): void {
  if (isOver() || !picked.length || document.body.classList.contains("busy")) return;
  const difference = hit(picked, x, y, slack);
  if (!difference) {
    misses++;
    pictures.showMiss(x, y);
  } else if (!found.includes(difference)) {
    found.push(difference);
    pictures.showMarks(found);
    if (found.length === picked.length) finished = Date.now();
  }
  showProgress();
}

function setRevealed(value: boolean): void {
  revealed = value;
  pictures.showMarks(revealed ? picked.map((box, index) => ({ ...box, number: index + 1 })) : found);
  byId("answers").hidden = !revealed;
  byId("tips").hidden = revealed;
  byId("reveal").textContent = revealed ? "Hide answers" : "Show answers";
  byId("reveal").setAttribute("aria-expanded", String(revealed));
  if (revealed) listAnswers();
  showProgress();
}

function listAnswers(): void {
  const hasSpare = puzzle!.differences.length > picked.length;
  byId("answers").replaceChildren(
    ...picked.map((difference, index) => {
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.className = "link";
      button.textContent = "Swap";
      button.setAttribute("aria-label", `Swap difference ${index + 1} for another one`);
      button.hidden = !hasSpare;
      button.addEventListener("click", () => {
        start(swap(puzzle!.differences, picked, index));
        setRevealed(true);
        byId("answers").querySelectorAll("button")[index]?.focus();
      });
      item.append(ANSWERS[difference.kind], button);
      return item;
    }),
  );
}

function showProgress(): void {
  const total = picked.length;
  const left = total - found.length;
  const noun = total === 1 ? "difference" : "differences";
  let headline = `Find ${inWords(total).toLowerCase()} ${noun}.`;
  if (!total) headline = puzzle ? "Nothing to find here." : "No puzzle yet.";
  else if (revealed) headline = "Here they are.";
  else if (!left) headline = total === 1 ? "Found it." : `All ${inWords(total).toLowerCase()} found.`;
  else if (found.length) headline = `${inWords(left)} left.`;
  byId("headline").textContent = headline;
  byId("caption").textContent = total
    ? `The same photo with ${inWords(total).toLowerCase()} ${total === 1 ? "change" : "changes"}`
    : "The same photo";
  for (const id of ["hint", "reveal", "print", "save"]) byId<HTMLButtonElement>(id).disabled = !total;
  byId<HTMLButtonElement>("hint").disabled ||= isOver();
  showScore();
}

function showScore(): void {
  if (!picked.length || revealed) {
    byId("score").textContent = "";
    return;
  }
  const time = clock(((finished || Date.now()) - started) / 1000);
  const wrong = misses === 1 ? "1 miss" : `${misses} misses`;
  byId("score").textContent = `${found.length} of ${picked.length}, ${wrong}, ${time}`;
}

function setBusy(busy: boolean): void {
  document.body.classList.toggle("busy", busy);
  byId("pictures").setAttribute("aria-busy", String(busy));
  if (busy) {
    byId("headline").textContent = "Changing a few things.";
    byId("score").textContent = "";
    for (const id of ["hint", "reveal", "print", "save"]) byId<HTMLButtonElement>(id).disabled = true;
    pictures.clear();
  }
}

function say(message: string): void {
  byId("message").textContent = message;
}

async function openPhoto(source: Blob): Promise<void> {
  try {
    photo = await shrink(source);
  } catch {
    say("This file is not a photo, or the browser cannot read it.");
    return;
  }
  example = undefined;
  await show();
}

async function openExample(name: string): Promise<void> {
  try {
    const response = await fetch(`/examples/${name}.jpg`);
    if (!response.ok) throw new Error();
    photo = await response.blob();
  } catch {
    say("Could not load the example. Check your connection and try again.");
    showProgress();
    return;
  }
  example = name;
  await show();
}

/** The photo itself appears at once, the changes follow. */
async function show(): Promise<void> {
  for (const button of byId("examples").children) {
    button.setAttribute("aria-pressed", String((button as HTMLElement).dataset.name === example));
  }
  const url = URL.createObjectURL(photo!);
  const preview = await loadImage(url);
  URL.revokeObjectURL(url);
  puzzle = undefined;
  picked = found = [];
  pictures.setSize(preview.naturalWidth, preview.naturalHeight);
  byId("pictures").classList.toggle("tall", preview.naturalWidth / preview.naturalHeight < 0.85);
  pictures.canvases[0]!.getContext("2d")!.drawImage(preview, 0, 0);
  await load();
}

/** A link to an example opens the same puzzle for somebody else. */
function rememberInUrl(): void {
  const query = new URLSearchParams();
  if (example) {
    query.set("photo", example);
    query.set("seed", String(seed));
    query.set("count", String(wanted));
    query.set("level", level.value);
    if (mono.checked) query.set("mono", "1");
  }
  history.replaceState(null, "", query.size ? `?${query}` : location.pathname);
}

function readUrl(): string {
  const query = new URLSearchParams(location.search);
  const number = (name: string, fallback: number, max: number) => {
    const value = Number(query.get(name));
    return Number.isInteger(value) && value >= 1 && value <= max ? value : fallback;
  };
  seed = number("seed", seed, 1e6);
  wanted = number("count", wanted, MAX_COUNT);
  if (LEVELS.includes(query.get("level") ?? "")) level.value = query.get("level")!;
  mono.checked = query.has("mono");
  return EXAMPLES.find((name) => name === query.get("photo")) ?? EXAMPLES[0]!;
}

const sheet = () => drawSheet(pictures.canvases[0]!, pictures.canvases[1]!, picked);

async function print(): Promise<void> {
  const page = byId<HTMLImageElement>("sheet");
  page.src = sheet().toDataURL("image/jpeg", 0.93);
  await page.decode();
  window.print();
}

async function save(): Promise<void> {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(await toBlob(sheet()));
  link.download = "spot-the-difference.jpg";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

pictures.onPick = guess;
pictures.onZoom = (zoom) => {
  byId<HTMLButtonElement>("zoom-out").disabled = zoom <= 1;
};

for (const name of EXAMPLES) {
  const button = document.createElement("button");
  button.type = "button";
  button.dataset.name = name;
  button.setAttribute("aria-label", `Example: ${name}`);
  button.innerHTML = `<img src="/examples/${name}.jpg" alt="" />`;
  button.addEventListener("click", () => void openExample(name));
  byId("examples").append(button);
}

byId("open").addEventListener("click", () => file.click());
file.addEventListener("change", () => {
  const chosen = file.files?.[0];
  if (chosen) void openPhoto(chosen);
  file.value = "";
});
byId("again").addEventListener("click", () => {
  seed = 1 + Math.floor(Math.random() * 1e6);
  void load();
});
mono.addEventListener("change", () => void load());
count.addEventListener("input", () => {
  wanted = Number(count.value);
  choose();
  rememberInUrl();
});
level.addEventListener("change", () => {
  choose();
  rememberInUrl();
});
byId("hint").addEventListener("click", () => {
  const hidden = picked.filter((difference) => !found.includes(difference));
  const chosen = hidden[Math.floor(Math.random() * hidden.length)];
  if (chosen) pictures.showHint(chosen);
});
byId("reveal").addEventListener("click", () => setRevealed(!revealed));
byId("print").addEventListener("click", () => void print());
byId("save").addEventListener("click", () => void save());
byId("zoom-in").addEventListener("click", () => pictures.zoomBy(1.6));
byId("zoom-out").addEventListener("click", () => pictures.zoomBy(1 / 1.6));
document.addEventListener("dragover", (event) => event.preventDefault());
document.addEventListener("drop", (event) => {
  event.preventDefault();
  const dropped = event.dataTransfer?.files[0];
  if (dropped) void openPhoto(dropped);
});
setInterval(() => {
  if (!isOver() && !document.body.classList.contains("busy")) showScore();
}, 1000);

void openExample(readUrl());
