import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterAll, afterEach, beforeAll } from "vitest";
import { resetFakeBackend, server } from "./server";

// Any request without a matching handler fails the test instead of going to the real network
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  cleanup();
  resetFakeBackend();
});
afterAll(() => server.close());
