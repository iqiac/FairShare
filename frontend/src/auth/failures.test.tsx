import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { renderApp } from "../test/renderApp";
import { alice, expireSession, loginAs, server } from "../test/server";

describe("registering while the server is unreachable", () => {
  it("says so in plain words", async () => {
    server.use(http.post("/api/auth/register", () => HttpResponse.error()));
    const { user } = renderApp("/register");

    await user.type(await screen.findByPlaceholderText("Username"), "carol");
    await user.type(screen.getByPlaceholderText("Email"), "carol@example.com");
    await user.type(screen.getByPlaceholderText("Password"), "pw");
    await user.type(screen.getByPlaceholderText("Repeat password"), "pw");
    await user.click(screen.getByRole("button", { name: "Create account" }));

    expect(
      await screen.findByText("Can't reach the server. Check your connection."),
    ).toBeInTheDocument();
  });
});

describe("logging out", () => {
  it("says so and stays logged in when the server fails to log out", async () => {
    loginAs(alice);
    server.use(
      http.post(
        "/api/auth/logout",
        () => new HttpResponse(null, { status: 500 }),
      ),
    );
    const { user } = renderApp("/");

    await user.click(await screen.findByRole("button", { name: "Log out" }));

    // The cookie still exists, so showing the login page would be a lie:
    // the next reload would log the user straight back in
    expect(
      await screen.findByText("Something went wrong. Please try again."),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Log out" })).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Log in" }),
    ).not.toBeInTheDocument();
  });

  it("still ends on the login page if the session had already expired", async () => {
    loginAs(alice);
    server.use(
      http.post(
        "/api/auth/logout",
        () => new HttpResponse(null, { status: 401 }),
      ),
    );
    const { user } = renderApp("/");
    const logout = await screen.findByRole("button", { name: "Log out" });

    expireSession();
    await user.click(logout);

    expect(
      await screen.findByRole("button", { name: "Log in" }),
    ).toBeInTheDocument();
  });
});
