import { ApiError, getCsrfToken, redirectToLogin, resolveApiUrl } from "./client";
import type { ApiErrorBody, QueryRequest, QueryStreamEvent } from "./types";
import { API_BASE } from "./types";

/** Parse one raw SSE frame block ("event: x\ndata: {...}") into a typed event. */
export function parseSseFrame(raw: string): QueryStreamEvent | null {
  let event = "message";
  const dataLines: string[] = [];
  for (const line of raw.split("\n")) {
    if (line.startsWith("event:")) {
      event = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).replace(/^ /, ""));
    }
  }
  if (dataLines.length === 0) {
    return null;
  }
  const payload = dataLines.join("\n");
  try {
    return { event, data: JSON.parse(payload) as Record<string, unknown> };
  } catch {
    return { event, data: { raw: payload } };
  }
}

/** Incremental SSE decoder that tolerates frames split across network chunks. */
export class SseParser {
  private buffer = "";

  push(chunk: string): QueryStreamEvent[] {
    this.buffer += chunk.replace(/\r\n/g, "\n");
    const events: QueryStreamEvent[] = [];
    let boundary = this.buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const raw = this.buffer.slice(0, boundary);
      this.buffer = this.buffer.slice(boundary + 2);
      const event = parseSseFrame(raw);
      if (event) {
        events.push(event);
      }
      boundary = this.buffer.indexOf("\n\n");
    }
    return events;
  }

  flush(): QueryStreamEvent[] {
    if (this.buffer.trim() === "") {
      this.buffer = "";
      return [];
    }
    const event = parseSseFrame(this.buffer);
    this.buffer = "";
    return event ? [event] : [];
  }
}

/**
 * Consume `POST /query/stream` and invoke `onEvent` for every SSE frame.
 * The abort signal from the caller cancels the request cleanly.
 */
export async function streamQuery(
  body: QueryRequest,
  onEvent: (event: QueryStreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const headers: Record<string, string> = {
    Accept: "text/event-stream",
    "Content-Type": "application/json",
  };
  const csrf = getCsrfToken();
  if (csrf) {
    headers["X-CSRF-Token"] = csrf;
  }
  const response = await fetch(resolveApiUrl(API_BASE, "/query/stream"), {
    method: "POST",
    headers,
    body: JSON.stringify(body),
    credentials: "same-origin",
    signal: signal ?? null,
  });
  if (response.status === 401) {
    redirectToLogin();
    throw new ApiError(401, "unauthorized", "La sesión expiró.");
  }
  if (!response.ok || response.body === null) {
    let parsed: ApiErrorBody | null;
    try {
      parsed = (await response.json()) as ApiErrorBody;
    } catch {
      parsed = null;
    }
    throw new ApiError(
      response.status,
      parsed?.error?.code ?? `http_${response.status}`,
      parsed?.error?.message ?? `Error HTTP ${response.status}`,
    );
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  const parser = new SseParser();
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) {
        break;
      }
      for (const event of parser.push(decoder.decode(value, { stream: true }))) {
        onEvent(event);
      }
    }
    for (const event of parser.flush()) {
      onEvent(event);
    }
  } finally {
    reader.releaseLock();
  }
}
