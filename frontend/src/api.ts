export type Span = {
  id: string;
  start: number;
  end: number;
  type: string;
  source: string;
  score: number | null;
  decision: string;
};
export type Doc = {
  id: string;
  name: string;
  revision: string;
  text: string;
  masked: string;
  state: string;
  candidates: Span[];
  flags: Span[];
  detected: number;
  conflicts: string[];
  sensitivity?: "standard" | "review";
  queue?: { id: string; name: string; state: string; index: number }[];
};
export type Health = {
  size: number;
  pages: number;
  limit: number;
  ner?: string;
  review?: number;
  threshold?: number;
  checkpoint?: string;
  ollama?: boolean;
  installed?: boolean;
  model?: string;
};
export async function api<T>(
  path: string,
  body?: unknown,
  method = body ? "POST" : "GET",
): Promise<T> {
  const form = body instanceof FormData;
  const r = await fetch("/api/v1/" + path, {
    method,
    headers: {
      "X-Privacy": "1",
      ...(!form && body ? { "Content-Type": "application/json" } : {}),
    },
    body: form ? body : JSON.stringify(body),
    cache: "no-store",
  });
  if (!r.ok)
    throw Error((await r.json().catch(() => null))?.error?.code ?? "failure");
  return r.json();
}
export function slice(text: string, a: number, b: number) {
  return Array.from(text).slice(a, b).join("");
}
