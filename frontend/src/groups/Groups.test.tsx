import { screen, within } from "@testing-library/dom";
import { delay, http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { renderApp } from "../test/renderApp";
import {
  alice,
  bob,
  BOBS_PASSWORD,
  currentUser,
  expireSession,
  loginAs,
  server,
} from "../test/server";

function group(name: string, adminId: string) {
  return {
    id: crypto.randomUUID(),
    name,
    admin_id: adminId,
    invite_token: crypto.randomUUID(),
    created_at: "2026-12-01T12:00:00Z",
  };
}

/** Serve a fixed list of groups, as the backend would for the logged-in user. */
function serveGroups(groups: ReturnType<typeof group>[]) {
  server.use(http.get("/api/groups", () => HttpResponse.json(groups)));
}

describe("group list", () => {
  it("links to each of the user's groups", async () => {
    loginAs(alice);
    const trip = group("Ski trip", alice.id);
    serveGroups([trip, group("Flat", bob.id)]);

    renderApp("/");

    const link = await screen.findByRole("link", { name: /Ski trip/ });
    expect(link).toHaveAttribute("href", `/groups/${trip.id}`);
    expect(screen.getByRole("link", { name: /Flat/ })).toBeInTheDocument();
  });

  it("marks the groups the user administers", async () => {
    loginAs(alice);
    serveGroups([group("Ski trip", alice.id), group("Flat", bob.id)]);

    renderApp("/");

    const own = await screen.findByRole("link", { name: /Ski trip/ });
    expect(within(own).getByText("admin")).toBeInTheDocument();
    const other = screen.getByRole("link", { name: /Flat/ });
    expect(within(other).queryByText("admin")).not.toBeInTheDocument();
  });

  it("explains what to do when there are no groups", async () => {
    loginAs(alice);

    renderApp("/");

    expect(await screen.findByText(/No groups yet/)).toBeInTheDocument();
  });

  it("shows an error when the groups can't be loaded", async () => {
    loginAs(alice);
    server.use(
      http.get("/api/groups", () =>
        HttpResponse.json({ detail: "Internal server error" }, { status: 500 }),
      ),
    );

    renderApp("/");

    expect(
      await screen.findByText("Internal server error"),
    ).toBeInTheDocument();
  });
});

describe("creating a group", () => {
  /** A tiny stateful backend for this flow: what's created is listed afterwards. */
  function serveCreatableGroups() {
    const groups: ReturnType<typeof group>[] = [];
    server.use(
      http.get("/api/groups", () => HttpResponse.json(groups)),
      http.post("/api/groups", async ({ request }) => {
        const { name } = (await request.json()) as { name: string };
        const created = group(name, alice.id);
        groups.push(created);
        return HttpResponse.json(created, { status: 201 });
      }),
    );
  }

  it("adds the new group to the list and clears the field", async () => {
    loginAs(alice);
    serveCreatableGroups();
    const { user } = renderApp("/");

    const field = await screen.findByPlaceholderText(/Group name/);
    await user.type(field, "Ski trip");
    await user.click(screen.getByRole("button", { name: "Create group" }));

    expect(
      await screen.findByRole("link", { name: /Ski trip/ }),
    ).toBeInTheDocument();
    expect(field).toHaveValue("");
  });

  it("keeps the name and shows the error when creating fails", async () => {
    loginAs(alice);
    server.use(
      http.post("/api/groups", () =>
        HttpResponse.json(
          {
            detail: [
              { loc: ["body", "name"], msg: "Name too long", type: "x" },
            ],
          },
          { status: 422 },
        ),
      ),
    );
    const { user } = renderApp("/");

    const field = await screen.findByPlaceholderText(/Group name/);
    await user.type(field, "Ski trip");
    await user.click(screen.getByRole("button", { name: "Create group" }));

    expect(await screen.findByText("Name too long")).toBeInTheDocument();
    expect(field).toHaveValue("Ski trip");
  });
});

describe("group page", () => {
  it("opens from the list", async () => {
    loginAs(alice);
    const trip = group("Ski trip", alice.id);
    serveGroups([trip]);
    server.use(
      http.get(`/api/groups/${trip.id}`, () =>
        HttpResponse.json({ ...trip, members: [] }),
      ),
    );
    const { user } = renderApp("/");

    await user.click(await screen.findByRole("link", { name: /Ski trip/ }));

    expect(
      await screen.findByRole("heading", { name: "Ski trip" }),
    ).toBeInTheDocument();
  });

  it("says so when the group doesn't exist or isn't the user's", async () => {
    loginAs(alice);
    server.use(
      http.get("/api/groups/:groupId", () =>
        HttpResponse.json({ detail: "Group not found" }, { status: 404 }),
      ),
    );

    renderApp(`/groups/${crypto.randomUUID()}`);

    expect(await screen.findByText("Group not found")).toBeInTheDocument();
  });
});

describe("sessions and cached data", () => {
  it("returns to the login page when the session expires mid-use", async () => {
    loginAs(alice);
    server.use(
      http.post("/api/groups", () =>
        currentUser()
          ? HttpResponse.json(group("Ski trip", alice.id), { status: 201 })
          : new HttpResponse(null, { status: 401 }),
      ),
    );
    const { user } = renderApp("/");
    const field = await screen.findByPlaceholderText(/Group name/);

    expireSession(); // e.g. the cookie ran out while the page was open
    await user.type(field, "Ski trip");
    await user.click(screen.getByRole("button", { name: "Create group" }));

    expect(
      await screen.findByRole("button", { name: "Log in" }),
    ).toBeInTheDocument();
  });

  it("never shows one user's groups to the next user on the same browser", async () => {
    loginAs(alice);
    server.use(
      http.get("/api/groups", async () => {
        if (currentUser()?.id === alice.id) {
          return HttpResponse.json([group("Alice's secret", alice.id)]);
        }
        // Bob's list never arrives, so anything listed must be left over
        await delay("infinite");
        return HttpResponse.json([]);
      }),
    );
    const { user } = renderApp("/");
    await screen.findByRole("link", { name: /Alice's secret/ });

    await user.click(screen.getByRole("button", { name: "Log out" }));
    await user.type(
      await screen.findByPlaceholderText("Username or email"),
      bob.username,
    );
    await user.type(
      screen.getByPlaceholderText("Password"),
      `${BOBS_PASSWORD}{Enter}`,
    );

    await screen.findByRole("heading", { name: "Your groups" });
    expect(screen.getByText("Loading…")).toBeInTheDocument();
    expect(screen.queryByText("Alice's secret")).not.toBeInTheDocument();
  });
});
