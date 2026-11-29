import assert from "node:assert/strict";
import test from "node:test";
import { createHousehold, createSampleHousehold } from "../src/services/api.js";

test("apiRequest maps 429 rate-limit responses to a readable error message", async () => {
  const prevFetch = globalThis.fetch;
  try {
    globalThis.fetch = async () =>
      new Response(
        JSON.stringify({
          detail: "Too many households created from this network. Please wait a minute and try again.",
        }),
        { status: 429, headers: { "Content-Type": "application/json" } }
      );

    await assert.rejects(
      () => createSampleHousehold(),
      (err) => err.status === 429 && /wait a minute/i.test(err.message)
    );

    globalThis.fetch = async () => new Response("rate limited", { status: 429 });
    await assert.rejects(
      () => createHousehold("Flat 4B", ["Ali", "Bilal"]),
      (err) => err.status === 429 && /too many requests/i.test(err.message)
    );
  } finally {
    globalThis.fetch = prevFetch;
  }
});
