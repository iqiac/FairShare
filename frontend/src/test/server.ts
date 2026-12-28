import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";

export type User = {
  id: string;
  username: string;
  email: string;
  is_active: boolean;
};

export const alice = {
  id: "01930000-0000-7000-8000-000000000001",
  username: "alice",
  email: "alice@example.com",
  is_active: true,
};
export const ALICES_PASSWORD = "secret";

export const bob: User = {
  id: "01930000-0000-7000-8000-000000000002",
  username: "bob",
  email: "bob@example.com",
  is_active: true,
};
export const BOBS_PASSWORD = "hunter2";

// The fake backend's state: registered accounts, and who the session cookie
// belongs to. Reset after every test.
let accounts: { user: User; password: string }[] = [];
let sessionUser: User | null = null;

function reset() {
  accounts = [
    { user: alice, password: ALICES_PASSWORD },
    { user: bob, password: BOBS_PASSWORD },
  ];
  sessionUser = null;
}
reset();

/** Start a test as if the browser already held a valid session cookie. */
export function loginAs(user: User) {
  sessionUser = user;
}

/** End the session on the server's side, as an expired cookie would. */
export function expireSession() {
  sessionUser = null;
}

/** Who the fake backend currently considers logged in, for per-test handlers. */
export function currentUser(): User | null {
  return sessionUser;
}

const unauthorized = () =>
  HttpResponse.json({ detail: "Invalid credentials" }, { status: 401 });

// A tiny fake backend for the auth endpoints, behaving like the real one.
export const handlers = [
  http.get("/api/users/me", () =>
    sessionUser ? HttpResponse.json(sessionUser) : unauthorized(),
  ),

  http.post("/api/auth/register", async ({ request }) => {
    const body = (await request.json()) as {
      username: string;
      email: string;
      password: string;
    };
    if (accounts.some((a) => a.user.username === body.username)) {
      return HttpResponse.json(
        { detail: "Username already taken" },
        { status: 400 },
      );
    }
    if (accounts.some((a) => a.user.email === body.email)) {
      return HttpResponse.json(
        { detail: "Email already registered" },
        { status: 400 },
      );
    }

    const user: User = {
      id: crypto.randomUUID(),
      username: body.username,
      email: body.email,
      is_active: true,
    };
    accounts.push({ user, password: body.password });
    return HttpResponse.json(user, { status: 201 });
  }),

  http.post("/api/auth/session", async ({ request }) => {
    const { identifier, password } = (await request.json()) as {
      identifier: string;
      password: string;
    };
    const account = accounts.find(
      (a) => a.user.username === identifier || a.user.email === identifier,
    );
    if (!account || account.password !== password) return unauthorized();
    sessionUser = account.user;
    return HttpResponse.json(account.user);
  }),

  // Default: no groups. Tests about groups replace this with their own data.
  http.get("/api/groups", () =>
    sessionUser ? HttpResponse.json([]) : unauthorized(),
  ),

  http.post("/api/auth/logout", () => {
    sessionUser = null;
    return new HttpResponse(null, { status: 204 });
  }),
];

export const server = setupServer(...handlers);

// Called after every test, so no session leaks into next one
export function resetFakeBackend() {
  reset();
  server.resetHandlers();
}
