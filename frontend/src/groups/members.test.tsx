import { screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { expect, it } from "vitest";
import { renderApp } from "../test/renderApp";
import { alice, bob, loginAs, server } from "../test/server";

const trip = {
  id: "01930000-0000-7000-8000-0000000000aa",
  name: "Ski trip",
  admin_id: alice.id,
  invite_token: "01930000-0000-7000-8000-0000000000bb",
  created_at: "2026-12-01T12:00:00Z",
  members: [
    {
      user_id: alice.id,
      username: alice.username,
      joined_at: "2026-12-01T12:00:00Z",
    },
    {
      user_id: bob.id,
      username: bob.username,
      joined_at: "2026-12-02T12:00:00Z",
    },
  ],
};

it("lists the members, marking the admin and the current user", async () => {
  loginAs(bob);
  server.use(http.get(`/api/groups/${trip.id}`, () => HttpResponse.json(trip)));

  renderApp(`/groups/${trip.id}`);

  const list = await screen.findByRole("list");
  const [aliceRow, bobRow] = within(list).getAllByRole("listitem");

  expect(
    screen.getByRole("heading", { name: "Members (2)" }),
  ).toBeInTheDocument();
  expect(within(aliceRow).getByText("alice")).toBeInTheDocument();
  expect(within(aliceRow).getByText("admin")).toBeInTheDocument();
  expect(within(aliceRow).queryByText("you")).not.toBeInTheDocument();
  expect(within(bobRow).getByText("bob")).toBeInTheDocument();
  expect(within(bobRow).getByText("you")).toBeInTheDocument();
  expect(within(bobRow).queryByText("admin")).not.toBeInTheDocument();
});
