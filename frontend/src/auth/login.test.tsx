import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { renderApp } from "../test/renderApp";
import { alice, loginAs } from "../test/server";

describe("startup", () => {
  it("sends a logged-out visitor to the login form", async () => {
    renderApp("/");

    expect(
      await screen.findByRole("button", { name: "Log in" }),
    ).toBeInTheDocument();
  });

  it("goes straight to the app with a valid session", async () => {
    loginAs(alice);

    renderApp("/");

    expect(
      await screen.findByRole("heading", { name: "Your groups" }),
    ).toBeInTheDocument();
    expect(screen.getByText("alice")).toBeInTheDocument();
  });

  it("redirects away from the login page when already logged in", async () => {
    loginAs(alice);

    renderApp("/login");

    expect(
      await screen.findByRole("heading", { name: "Your groups" }),
    ).toBeInTheDocument();
  });
});

describe("logging in", () => {
  it("shows an error and stays on the form for a wrong password", async () => {
    const { user } = renderApp("/login");

    await user.type(
      await screen.findByPlaceholderText("Username or email"),
      alice.username,
    );
    await user.type(screen.getByPlaceholderText("Password"), "wrong");
    await user.click(screen.getByRole("button", { name: "Log in" }));

    expect(
      await screen.findByText("Wrong username, email or password"),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Log in" })).toBeInTheDocument();
  });

  it("opens the app after a correct password", async () => {
    const { user } = renderApp("/login");

    await user.type(
      await screen.findByPlaceholderText("Username or email"),
      alice.username,
    );
    await user.type(screen.getByPlaceholderText("Password"), "secret");
    await user.click(screen.getByRole("button", { name: "Log in" }));

    expect(
      await screen.findByRole("heading", { name: "Your groups" }),
    ).toBeInTheDocument();
  });

  it("accepts the email address as well", async () => {
    const { user } = renderApp("/login");

    await user.type(
      await screen.findByPlaceholderText("Username or email"),
      alice.email,
    );
    await user.type(screen.getByPlaceholderText("Password"), "secret");
    await user.click(screen.getByRole("button", { name: "Log in" }));

    expect(
      await screen.findByRole("heading", { name: "Your groups" }),
    ).toBeInTheDocument();
  });

  it("submits with the Enter key", async () => {
    const { user } = renderApp("/login");

    await user.type(
      await screen.findByPlaceholderText("Username or email"),
      alice.username,
    );
    await user.type(screen.getByPlaceholderText("Password"), "secret{Enter}");

    expect(
      await screen.findByRole("heading", { name: "Your groups" }),
    ).toBeInTheDocument();
  });
});

describe("logging out", async () => {
  it("returns to the login form", async () => {
    loginAs(alice);
    const { user } = renderApp("/");

    await user.click(await screen.findByRole("button", { name: "Log out" }));

    expect(
      await screen.findByRole("button", { name: "Log in" }),
    ).toBeInTheDocument();
  });
});
