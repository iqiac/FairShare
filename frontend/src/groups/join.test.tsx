import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";
import { renderApp } from "../test/renderApp";
import {
  alice,
  ALICES_PASSWORD,
  bob,
  BOBS_PASSWORD,
  currentUser,
  expireSession,
  loginAs,
  server,
} from "../test/server";

const trip = {
  id: "01930000-0000-7000-8000-0000000000aa",
  name: "Ski trip",
  admin_id: alice.id,
  invite_token: "01930000-0000-7000-8000-0000000000bb",
  created_at: "2026-12-01T12:00:00Z",
};
const invitePath = `/join/${trip.invite_token}`;

/** The backend side of an invite: the trip accepts its token, members can view it. */
function serveTrip() {
  server.use(
    http.post("/api/groups/join/:token", ({ params }) => {
      if (!currentUser()) return new HttpResponse(null, { status: 401 });
      if (params.token !== trip.invite_token) {
        return HttpResponse.json(
          { detail: "Invite link is invalid or expired" },
          { status: 404 },
        );
      }
      return HttpResponse.json(trip, { status: 201 });
    }),
    http.get(`/api/groups/${trip.id}`, () =>
      HttpResponse.json({ ...trip, members: [] }),
    ),
  );
}

describe("joining via an invite link", () => {
  it("joins on a button press and opens the group", async () => {
    loginAs(bob);
    serveTrip();
    const { user } = renderApp(invitePath);

    await user.click(await screen.findByRole("button", { name: "Join group" }));

    expect(
      await screen.findByRole("heading", { name: "Ski trip" }),
    ).toBeInTheDocument();
    expect(window.location.pathname).toBe(`/groups/${trip.id}`);
  });

  it("shows the server's message for an invalid link", async () => {
    loginAs(bob);
    serveTrip();
    const { user } = renderApp(`/join/${crypto.randomUUID()}`);

    await user.click(await screen.findByRole("button", { name: "Join group" }));

    expect(
      await screen.findByText("Invite link is invalid or expired"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Go to your groups" }),
    ).toBeInTheDocument();
  });

  it("shows the server's message when already a member", async () => {
    loginAs(alice);
    server.use(
      http.post("/api/groups/join/:token", () =>
        HttpResponse.json(
          { detail: "Already a member of this group" },
          { status: 409 },
        ),
      ),
    );
    const { user } = renderApp(invitePath);

    await user.click(await screen.findByRole("button", { name: "Join group" }));

    expect(
      await screen.findByText("Already a member of this group"),
    ).toBeInTheDocument();
  });
});

describe("returning to the invite after logging in", () => {
  it("brings a logged-out friend back to the invite", async () => {
    serveTrip();
    const { user } = renderApp(invitePath);

    await user.type(
      await screen.findByPlaceholderText("Username or email"),
      bob.username,
    );
    await user.type(
      screen.getByPlaceholderText("Password"),
      `${BOBS_PASSWORD}{Enter}`,
    );

    expect(
      await screen.findByRole("button", { name: "Join group" }),
    ).toBeInTheDocument();
    expect(window.location.pathname).toBe(invitePath);
  });

  it("brings a friend without an account back after registering", async () => {
    serveTrip();
    const { user } = renderApp(invitePath);

    await user.click(await screen.findByRole("link", { name: "Create one" }));
    await user.type(await screen.findByPlaceholderText("Username"), "carol");
    await user.type(screen.getByPlaceholderText("Email"), "carol@example.com");
    await user.type(screen.getByPlaceholderText("Password"), "pw-carol");
    await user.type(screen.getByPlaceholderText("Repeat password"), "pw-carol");
    await user.click(screen.getByRole("button", { name: "Create account" }));

    await user.click(await screen.findByRole("button", { name: "Join group" }));
    expect(
      await screen.findByRole("heading", { name: "Ski trip" }),
    ).toBeInTheDocument();
  });

  it("returns to the page where the session expired", async () => {
    loginAs(bob);
    serveTrip();
    const { user } = renderApp(invitePath);
    const join = await screen.findByRole("button", { name: "Join group" });

    expireSession();
    await user.click(join); // 401: logged out app-wide

    await user.type(
      await screen.findByPlaceholderText("Username or email"),
      bob.username,
    );
    await user.type(
      screen.getByPlaceholderText("Password"),
      `${BOBS_PASSWORD}{Enter}`,
    );

    expect(
      await screen.findByRole("button", { name: "Join group" }),
    ).toBeInTheDocument();
  });

  it("continues to the invite when the session turns out to be valid after all", async () => {
    // First answer: nobody (e.g. the cookie had expired). By the time the login
    // page asks again, the user has logged in in another tab.
    loginAs(bob);
    server.use(
      http.get("/api/users/me", () => new HttpResponse(null, { status: 401 }), {
        once: true,
      }),
    );
    serveTrip();

    renderApp(invitePath);

    expect(
      await screen.findByRole("button", { name: "Join group" }),
    ).toBeInTheDocument();
    expect(window.location.pathname).toBe(invitePath);
  });

  it("starts at the start page after a deliberate logout", async () => {
    loginAs(alice);
    serveTrip();
    const { user } = renderApp(`/groups/${trip.id}`);
    await screen.findByRole("heading", { name: "Ski trip" });

    await user.click(screen.getByRole("button", { name: "Log out" }));
    await user.type(
      await screen.findByPlaceholderText("Username or email"),
      alice.username,
    );
    await user.type(
      screen.getByPlaceholderText("Password"),
      `${ALICES_PASSWORD}{Enter}`,
    );

    // The next person to log in may not be a member of Alice's group
    expect(
      await screen.findByRole("heading", { name: "Your groups" }),
    ).toBeInTheDocument();
  });
});

describe("invite link on the group page", () => {
  it("copies the full link", async () => {
    loginAs(alice);
    serveTrip();
    const { user } = renderApp(`/groups/${trip.id}`);

    await user.click(await screen.findByRole("button", { name: "Copy" }));

    expect(await navigator.clipboard.readText()).toBe(
      `${window.location.origin}/join/${trip.invite_token}`,
    );
    expect(screen.getByRole("button", { name: "Copied" })).toBeInTheDocument();
  });

  it("explains when copying isn't possible", async () => {
    loginAs(alice);
    serveTrip();
    const { user } = renderApp(`/groups/${trip.id}`);
    const copy = await screen.findByRole("button", { name: "Copy" });
    // As on plain HTTP, where browsers don't offer the clipboard
    vi.spyOn(navigator.clipboard, "writeText").mockRejectedValue(
      new Error("not allowed"),
    );

    await user.click(copy);

    expect(
      await screen.findByText(/Couldn't copy automatically/),
    ).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Invite link" })).toHaveValue(
      `${window.location.origin}/join/${trip.invite_token}`,
    );
  });
});
