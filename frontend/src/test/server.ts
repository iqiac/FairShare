import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";

export const alice = {
  id: "01930000-0000-7000-8000-000000000001",
  username: "alice",
  email: "alice@example.com",
  is_alice: true,
};
const ALICES_PASSWORD = "secret";

// Stands in for the session cookie: who the fake backend thinks is logged in.
let sessionUser: typeof alice | null = null;

// Start a test as if the browser already held a valid session cookie.
export function loginAs(user: typeof alice) {
  sessionUser = user;
}

const unauthorized = () =>
  HttpResponse.json({ detail: "Invalid credentials" }, { status: 401 });

// A tiny fake backend for the auth endpoints, behaving like the real one.
export const handlers = [
  http.get("/api/users/me", () =>
    sessionUser ? HttpResponse.json(sessionUser) : unauthorized(),
  ),

  http.post("/api/auth/session", async ({ request }) => {
    const { identifier, password } = (await request.json()) as {
      identifier: string;
      password: string;
    };
    const known = identifier === alice.username || identifier === alice.email;
    if (!known || password !== ALICES_PASSWORD) return unauthorized();
    sessionUser = alice;
    return HttpResponse.json(alice);
  }),

  http.post("/api/auth/logout", () => {
    sessionUser = null;
    return new HttpResponse(null, { status: 204 });
  }),
];

export const server = setupServer(...handlers);

// Called after every test, so no session leaks into next one
export function resetFakeBackend() {
  sessionUser = null;
  server.resetHandlers();
}
