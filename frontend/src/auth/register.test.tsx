import { screen } from "@testing-library/react";
import type { UserEvent } from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import { renderApp } from "../test/renderApp";
import { alice, loginAs, server } from "../test/server";

async function fillForm(
  user: UserEvent,
  fields: {
    username: string;
    email: string;
    password: string;
    repeat?: string;
  },
) {
  await user.type(
    await screen.findByPlaceholderText("Username"),
    fields.username,
  );
  await user.type(screen.getByPlaceholderText("Email"), fields.email);
  await user.type(screen.getByPlaceholderText("Password"), fields.password);
  await user.type(
    screen.getByPlaceholderText("Repeat password"),
    fields.repeat ?? fields.password,
  );
  await user.click(screen.getByRole("button", { name: "Create account" }));
}

describe("registering", () => {
  it("creates the account and logs straight in", async () => {
    const { user } = renderApp("/register");

    await fillForm(user, {
      username: "carol",
      email: "carol@example.com",
      password: "pw-carol",
    });

    expect(
      await screen.findByRole("heading", { name: "Your groups" }),
    ).toBeInTheDocument();
    expect(screen.getByText("carol")).toBeInTheDocument();
  });

  it("shows the server's message for a taken username", async () => {
    const { user } = renderApp("/register");

    await fillForm(user, {
      username: "alice",
      email: "new@example.com",
      password: "pw",
    });

    expect(
      await screen.findByText("Username already taken"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Create account" }),
    ).toBeInTheDocument();
  });

  it("shows the server's message for a registered email", async () => {
    const { user } = renderApp("/register");

    await fillForm(user, {
      username: "carol",
      email: alice.email,
      password: "pw",
    });

    expect(
      await screen.findByText("Email already registered"),
    ).toBeInTheDocument();
  });

  it("shows validation messages from the server", async () => {
    server.use(
      http.post("/api/auth/register", () =>
        HttpResponse.json(
          {
            detail: [
              {
                loc: ["body", "password"],
                msg: "Password too short",
                type: "x",
              },
            ],
          },
          { status: 422 },
        ),
      ),
    );
    const { user } = renderApp("/register");

    await fillForm(user, {
      username: "carol",
      email: "carol@example.com",
      password: "pw",
    });

    expect(await screen.findByText("Password too short")).toBeInTheDocument();
  });

  it("rejects mismatched passwords without contacting the server", async () => {
    let registerCalled = false;
    server.use(
      http.post("/api/auth/register", () => {
        registerCalled = true;
        return HttpResponse.json({}, { status: 500 });
      }),
    );
    const { user } = renderApp("/register");

    await fillForm(user, {
      username: "carol",
      email: "carol@example.com",
      password: "pw-carol",
      repeat: "pw-typo",
    });

    expect(
      await screen.findByText("Passwords don't match"),
    ).toBeInTheDocument();
    expect(registerCalled).toBe(false);
  });

  it("redirects away when already logged in", async () => {
    loginAs(alice);

    renderApp("/register");

    expect(
      await screen.findByRole("heading", { name: "Your groups" }),
    ).toBeInTheDocument();
  });
});

describe("navigation between login and register", () => {
  it("links from the login page to registration and back", async () => {
    const { user } = renderApp("/login");

    await user.click(await screen.findByRole("link", { name: "Create one" }));
    expect(
      await screen.findByRole("heading", { name: "Create an account" }),
    ).toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: "Log in" }));
    expect(
      await screen.findByRole("button", { name: "Log in" }),
    ).toBeInTheDocument();
  });
});
