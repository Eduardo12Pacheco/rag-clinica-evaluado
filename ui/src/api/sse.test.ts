import { afterEach, describe, expect, it, vi } from "vitest";

import { SseParser, parseSseFrame, streamQuery } from "./sse";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("SSE parsing", () => {
  it("parses event and JSON data frames", () => {
    const event = parseSseFrame('event: guard\ndata: {"action":"pass","rule":null}');
    expect(event).toEqual({ event: "guard", data: { action: "pass", rule: null } });
  });

  it("handles multi-line data and comment frames", () => {
    const event = parseSseFrame("event: retrieval\ndata: {\"a\":1,\ndata: \"b\":2}");
    expect(event?.data).toEqual({ a: 1, b: 2 });
    expect(parseSseFrame(": keep-alive")).toBeNull();
  });

  it("reassembles frames split across network chunks", () => {
    const parser = new SseParser();
    expect(parser.push('event: node_started\ndata: {"node":"in')).toEqual([]);
    expect(parser.push('take"}\n\nevent: done\ndata: {}\n\n')).toEqual([
      { event: "node_started", data: { node: "intake" } },
      { event: "done", data: {} },
    ]);
  });

  it("flushes a trailing frame without a blank line", () => {
    const parser = new SseParser();
    parser.push("event: answer\ndata: {}\n");
    expect(parser.flush()).toEqual([{ event: "answer", data: {} }]);
  });

  it("streams query events from a ReadableStream", async () => {
    const encoder = new TextEncoder();
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(encoder.encode('event: run_started\ndata: {"run_id":"r1"}\n\n'));
        controller.enqueue(encoder.encode('event: done\ndata: {"run_id":"r1"}\n\n'));
        controller.close();
      },
    });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(stream, { status: 200 })));
    const received: string[] = [];
    await streamQuery({ question: "¿Horario?" }, (event) => received.push(event.event));
    expect(received).toEqual(["run_started", "done"]);
  });

  it("raises a normalised error for a failed stream", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ error: { code: "bad", message: "Falló" } }), {
          status: 500,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );
    await expect(streamQuery({ question: "x" }, () => undefined)).rejects.toMatchObject({
      status: 500,
      code: "bad",
    });
  });
});
