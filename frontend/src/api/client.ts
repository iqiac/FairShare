import createClient from "openapi-fetch";
import type { paths } from "./schema";

// Every request goes to /api on the same origin: Vite's proxy in development,
// Caddy in production. The browser attaches the session cookie by itself.
export const api = createClient<paths>({
  // Absolute, because Node's fetch (used in tests) rejects relative URLs.
  // In the browser, this is the same as plain "/api".
  baseUrl: `${window.location.origin}/api`,
  // Look fetch ip on every call instead of capruting it once at import,
  // so the test mock server, which replaces fetch later, is actually used.
  fetch: (request) => globalThis.fetch(request),
});
