import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { renderApp } from "../test/renderApp";
import { alice, loginAs, server } from "../test/server";

describe("when the server fails during login", () => {
  async function submitLogin() {
    const { user } = renderApp("/login");
    await user.type(
      await screen.findByPlaceholderText("Username or email"),
      "alice",
    );
    await user.type(screen.getByPlaceholderText("Password"), "secret{Enter}");
  }

  it("doesn't blame the password for a server error", async () => {
    server.use(
      http.post("/api/auth/session", () =>
        HttpResponse.json({ detail: "Internal server error" }, { status: 500 }),
      ),
    );

    await submitLogin();

    expect(
      await screen.findByText("Something went wrong. Please try again."),
    ).toBeInTheDocument();
    expect(
      screen.queryByText("Wrong username, email or password"),
    ).not.toBeInTheDocument();
  });

  it("says so when the server can't be reached", async () => {
    server.use(http.post("/api/auth/session", () => HttpResponse.error()));

    await submitLogin();

    expect(
      await screen.findByText("Can't reach the server. Check your connection."),
    ).toBeInTheDocument();
  });
});

describe("when the server fails at startup", () => {
  it("shows an error instead of the login form, and stays on the page", async () => {
    loginAs(alice); // A valid session that the server can't confirm right now
    server.use(
      http.get("/api/users/me", () => new HttpResponse(null, { status: 500 })),
    );

    renderApp("/");

    expect(
      await screen.findByRole("button", { name: "Retry" }),
    ).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Log in" }),
    ).not.toBeInTheDocument();
    // Not redirected to /login, so a retry returns the user to the page they opened
    expect(window.location.pathname).toBe("/");
  });

  it("continues into the app once a retry succeeds", async () => {
    loginAs(alice);
    server.use(
      http.get("/api/users/me", () => new HttpResponse(null, { status: 500 })),
    );
    const { user } = renderApp("/");
    const retry = await screen.findByRole("button", { name: "Retry" });

    server.resetHandlers(); // The server recovers
    await user.click(retry);

    expect(
      await screen.findByRole("heading", { name: "Your groups" }),
    ).toBeInTheDocument();
  });
});
