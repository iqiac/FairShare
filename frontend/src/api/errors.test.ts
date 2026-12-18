import { expect, it } from "vitest";
import { errorMessage } from "./errors";

it.each([
  [{ detail: "Email already registered" }, "Email already registered"],
  [{ detail: [{ msg: "a" }, { msg: "b" }] }, "a. b"],
  [{ detail: [{ nope: 1 }, null, 5] }, "fallback"],
  [{ detail: [] }, "fallback"],
  ["<html>502 Bad Gateway</html>", "fallback"],
  [null, "fallback"],
  [undefined, "fallback"],
  [42, "fallback"],
  [{}, "fallback"],
])("%j -> %s", (input, expected) => {
  expect(errorMessage(input, "fallback")).toBe(expected);
});
