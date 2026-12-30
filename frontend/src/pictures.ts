import { pencilCircle } from "./pencil";
import type { Box } from "./puzzle";

const MAX_ZOOM = 6;
const CLICK_PX = 6;
const KEY_STEP = 0.02;
const HINT_MS = 3000;
const MISS_MS = 700;

export interface Mark extends Box {
  /** A number is shown next to answers that were given away. */
  number?: number;
}

/** The two pictures. They zoom, pan and show the same marks together. */
export class Pictures {
  onPick: (x: number, y: number, slack: number) => void = () => {};
  onZoom: (zoom: number) => void = () => {};
  readonly canvases: HTMLCanvasElement[] = [];

  private readonly sheets: HTMLElement[] = [];
  private readonly overlays: SVGSVGElement[] = [];
  private width = 3;
  private height = 2;
  private zoom = 1;
  private left = 0;
  private top = 0;
  private cursor = { x: 0.5, y: 0.5 };
  private readonly pointers = new Map<number, { x: number; y: number }>();
  private travelled = 0;
  private hintTimer = 0;

  constructor(private readonly views: HTMLElement[]) {
    for (const [index, view] of views.entries()) {
      view.innerHTML =
        '<div class="sheet"><canvas></canvas><svg aria-hidden="true">' +
        '<g class="marks"></g><g class="misses"></g><path class="hint"/><g class="cursor"><circle r="1"/></g></svg></div>';
      this.sheets.push(view.querySelector<HTMLElement>(".sheet")!);
      this.canvases.push(view.querySelector("canvas")!);
      this.overlays.push(view.querySelector("svg")!);
      view.tabIndex = 0;
      view.setAttribute("role", "application");
      view.setAttribute(
        "aria-label",
        `${index ? "Changed picture" : "Original photo"}. Arrows move the pointer, Enter marks a difference.`,
      );
      this.listen(view);
    }
    new ResizeObserver(() => this.applyView()).observe(views[0]!);
  }

  setSize(width: number, height: number): void {
    [this.width, this.height] = [width, height];
    for (const [index, view] of this.views.entries()) {
      view.parentElement!.style.setProperty("--ratio", String(width / height));
      this.canvases[index]!.width = width;
      this.canvases[index]!.height = height;
      this.overlays[index]!.setAttribute("viewBox", `0 0 ${width} ${height}`);
    }
    this.cursor = { x: 0.5, y: 0.5 };
    this.setZoom(1);
  }

  showMarks(marks: Mark[]): void {
    const minimum = 0.02 * Math.max(this.width, this.height);
    const size = 0.036 * Math.max(this.width, this.height);
    const drawn = marks.map((mark) => {
      const path = pencilCircle(mark, minimum);
      const label = mark.number === undefined ? "" : this.label(mark, mark.number, size);
      return `<g><path class="under" pathLength="1" d="${path}"/><path class="line" pathLength="1" d="${path}"/>${label}</g>`;
    });
    for (const overlay of this.overlays) {
      const layer = overlay.querySelector(".marks")!;
      // Circles that are already there stay, so only a new one is drawn stroke by stroke.
      if (
        marks.length > layer.childElementCount &&
        layer.childElementCount &&
        marks[0]?.number === undefined
      ) {
        layer.insertAdjacentHTML("beforeend", drawn.slice(layer.childElementCount).join(""));
      } else {
        layer.innerHTML = drawn.join("");
      }
    }
  }

  /** Next to the circle, where it does not cover the difference. */
  private label(mark: Mark, number: number, size: number): string {
    const width = size * 0.6 * String(number).length;
    const right = mark.x + mark.width * 1.12 + size * 0.3;
    const x = right + width < this.width ? right : mark.x - mark.width * 0.12 - size * 0.3 - width;
    const y = Math.max(mark.y + size * 0.3, size);
    return `<text x="${x}" y="${y}" font-size="${size}">${number}</text>`;
  }

  showMiss(x: number, y: number): void {
    const arm = 7 / this.pixelSize();
    for (const overlay of this.overlays) {
      const cross = document.createElementNS("http://www.w3.org/2000/svg", "path");
      cross.setAttribute(
        "d",
        `M${x - arm} ${y - arm}l${arm * 2} ${arm * 2}m0 ${-arm * 2}l${-arm * 2} ${arm * 2}`,
      );
      overlay.querySelector(".misses")!.append(cross);
      setTimeout(() => cross.remove(), MISS_MS);
    }
  }

  /** Darkens everything but a round area with the difference somewhere in it. */
  showHint(box: Box): void {
    const radius = Math.max(0.16 * Math.max(this.width, this.height), box.width, box.height);
    const angle = Math.random() * 2 * Math.PI;
    const x = box.x + box.width / 2 + Math.cos(angle) * radius * 0.4;
    const y = box.y + box.height / 2 + Math.sin(angle) * radius * 0.4;
    const hole = `M${x - radius} ${y}a${radius} ${radius} 0 1 0 ${radius * 2} 0a${radius} ${radius} 0 1 0 ${-radius * 2} 0`;
    this.setHint(`M0 0H${this.width}V${this.height}H0z${hole}`);
    this.setZoom(1);
    this.hintTimer = setTimeout(() => this.setHint(""), HINT_MS);
  }

  private setHint(path: string): void {
    clearTimeout(this.hintTimer);
    for (const overlay of this.overlays) overlay.querySelector(".hint")!.setAttribute("d", path);
  }

  clear(): void {
    this.setHint("");
    this.showMarks([]);
  }

  /** Keeps the point of the view, given in shares of its size, where it is. */
  setZoom(zoom: number, atX = 0.5, atY = 0.5): void {
    const next = Math.min(Math.max(zoom, 1), MAX_ZOOM);
    this.left += atX / this.zoom - atX / next;
    this.top += atY / this.zoom - atY / next;
    this.zoom = next;
    this.applyView();
    this.onZoom(next);
  }

  zoomBy(factor: number): void {
    this.setZoom(this.zoom * factor);
  }

  private applyView(): void {
    const limit = 1 - 1 / this.zoom;
    this.left = Math.min(Math.max(this.left, 0), limit);
    this.top = Math.min(Math.max(this.top, 0), limit);
    for (const sheet of this.sheets) {
      sheet.style.transform = `scale(${this.zoom}) translate(${-this.left * 100}%, ${-this.top * 100}%)`;
      sheet.parentElement!.classList.toggle("zoomed", this.zoom > 1);
    }
    // Lines stay as thick as they are, however large the picture is.
    for (const overlay of this.overlays) overlay.style.setProperty("--pixel", String(1 / this.pixelSize()));
    this.drawCursor();
  }

  /** How many screen pixels one picture pixel takes. */
  private pixelSize(): number {
    return (this.views[0]!.clientWidth / this.width) * this.zoom;
  }

  private drawCursor(): void {
    const place = `translate(${this.cursor.x * this.width} ${this.cursor.y * this.height}) scale(${11 / this.pixelSize()})`;
    for (const overlay of this.overlays) overlay.querySelector(".cursor")!.setAttribute("transform", place);
  }

  private setCursor(x: number, y: number): void {
    this.cursor = { x: Math.min(Math.max(x, 0), 1), y: Math.min(Math.max(y, 0), 1) };
    this.drawCursor();
  }

  private pickAtCursor(slackPx: number): void {
    this.onPick(this.cursor.x * this.width, this.cursor.y * this.height, slackPx / this.pixelSize());
  }

  private listen(view: HTMLElement): void {
    const share = (event: PointerEvent | WheelEvent) => {
      const bounds = view.getBoundingClientRect();
      return {
        x: (event.clientX - bounds.left) / bounds.width,
        y: (event.clientY - bounds.top) / bounds.height,
      };
    };
    const point = ({ x, y }: { x: number; y: number }) =>
      this.setCursor(this.left + x / this.zoom, this.top + y / this.zoom);

    view.addEventListener("pointerdown", (event) => {
      if (event.button !== 0) return;
      if (!this.pointers.size) this.travelled = 0;
      this.pointers.set(event.pointerId, share(event));
      view.setPointerCapture(event.pointerId);
    });
    view.addEventListener("pointermove", (event) => {
      const now = share(event);
      const before = this.pointers.get(event.pointerId);
      if (!before) {
        view.parentElement!.parentElement!.classList.add("pointing");
        view.classList.add("pointed");
        point(now);
        return;
      }
      this.travelled += Math.hypot(event.movementX, event.movementY);
      const others = [...this.pointers].filter(([id]) => id !== event.pointerId).map(([, place]) => place);
      if (others[0]) {
        this.travelled = Infinity;
        const spread = (place: { x: number; y: number }) =>
          Math.hypot(place.x - others[0]!.x, place.y - others[0]!.y);
        const middleX = (now.x + others[0].x) / 2;
        const middleY = (now.y + others[0].y) / 2;
        this.setZoom((this.zoom * spread(now)) / Math.max(spread(before), 0.01), middleX, middleY);
      }
      if (this.zoom > 1 && this.travelled > CLICK_PX) {
        // Two fingers share the movement.
        this.left -= (now.x - before.x) / this.zoom / this.pointers.size;
        this.top -= (now.y - before.y) / this.zoom / this.pointers.size;
        this.applyView();
      }
      this.pointers.set(event.pointerId, now);
    });
    view.addEventListener("pointerup", (event) => {
      if (!this.pointers.delete(event.pointerId) || this.travelled > CLICK_PX) return;
      point(share(event));
      this.pickAtCursor(event.pointerType === "mouse" ? 8 : 16);
    });
    view.addEventListener("pointercancel", (event) => this.pointers.delete(event.pointerId));
    view.addEventListener("pointerleave", () => {
      view.parentElement!.parentElement!.classList.remove("pointing");
      view.classList.remove("pointed");
    });
    view.addEventListener(
      "wheel",
      (event) => {
        // A plain wheel scrolls the page, a pinch on a trackpad arrives with Ctrl.
        if (!event.ctrlKey && !event.metaKey) return;
        event.preventDefault();
        const at = share(event);
        this.setZoom(this.zoom * Math.exp(-event.deltaY / 150), at.x, at.y);
      },
      { passive: false },
    );
    view.addEventListener("keydown", (event) => {
      const step = (KEY_STEP * (event.shiftKey ? 4 : 1)) / this.zoom;
      const { x, y } = this.cursor;
      const ratio = this.width / this.height;
      if (event.key === "ArrowLeft") this.setCursor(x - step, y);
      else if (event.key === "ArrowRight") this.setCursor(x + step, y);
      else if (event.key === "ArrowUp") this.setCursor(x, y - step * ratio);
      else if (event.key === "ArrowDown") this.setCursor(x, y + step * ratio);
      else if (event.key === "Enter" || event.key === " ") this.pickAtCursor(12);
      else if (event.key === "+" || event.key === "=") this.setZoom(this.zoom * 1.5);
      else if (event.key === "-") this.setZoom(this.zoom / 1.5);
      else return;
      event.preventDefault();
      this.followCursor();
    });
  }

  private followCursor(): void {
    const size = 1 / this.zoom;
    const margin = size * 0.1;
    this.left = Math.min(Math.max(this.left, this.cursor.x + margin - size), this.cursor.x - margin);
    this.top = Math.min(Math.max(this.top, this.cursor.y + margin - size), this.cursor.y - margin);
    this.applyView();
  }
}
