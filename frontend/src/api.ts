import type { Difference } from "./puzzle";

export interface Puzzle {
  width: number;
  height: number;
  original: string;
  differences: Difference[];
}

export async function makePuzzle(
  photo: Blob,
  seed: number,
  mono: boolean,
  signal: AbortSignal,
): Promise<Puzzle> {
  const body = new FormData();
  body.append("picture", photo, "photo.jpg");
  body.append("seed", String(seed));
  body.append("mono", String(mono));

  let response: Response;
  try {
    response = await fetch("/api/puzzle", { method: "POST", body, signal });
  } catch (error) {
    if (signal.aborted) throw error;
    throw new Error("Could not reach the server. Check your connection and try again.", { cause: error });
  }
  if (response.ok) return (await response.json()) as Puzzle;
  const { detail } = (await response.json().catch(() => ({}))) as { detail?: unknown };
  throw new Error(typeof detail === "string" ? detail : "The server could not make a puzzle. Try again.");
}
