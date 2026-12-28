import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

// Paths in the schema already start with /api, so the base is just the page's
// own origin: Vite's proxy in development, Caddy in production. Spelled out
// because Node's fetch, used in tests, rejects relative URLs.
export const api = createClient<paths>({
  baseUrl: window.location.origin,
  // Look fetch up on every call, so the test mock server is actually used
  fetch: (request) => globalThis.fetch(request),
});

export type User = components["schemas"]["UserOut"];
export type Group = components["schemas"]["GroupOut"];
export type Member = components["schemas"]["MemberOut"];
