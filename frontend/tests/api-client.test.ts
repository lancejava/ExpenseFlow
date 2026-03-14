import test from "node:test";
import assert from "node:assert/strict";

import { API_BASE_URL, apiFetch, resolveApiUrl } from "../lib/api/client.ts";

test("api client defaults to the local backend port used by the app", () => {
  assert.equal(API_BASE_URL, "http://127.0.0.1:8001");
  assert.equal(resolveApiUrl("/auth/me"), "http://127.0.0.1:8001/auth/me");
});

test("api client wraps network failures with a readable backend error", async () => {
  const originalFetch = globalThis.fetch;
  globalThis.fetch = (async () => {
    throw new TypeError("Failed to fetch");
  }) as typeof fetch;

  try {
    await assert.rejects(
      async () => {
        await apiFetch("/auth/logout", { method: "POST" });
      },
      /Unable to reach the API at http:\/\/127\.0\.0\.1:8001/,
    );
  } finally {
    globalThis.fetch = originalFetch;
  }
});
