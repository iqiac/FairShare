import type { Location } from "react-router";

/** Remembering which page someone wanted before being sent to /login,
 * so logging in brings them back there instead of the start page.
 *
 * The page lives in router state, which only this app can set. A URL
 * parameter like /login?next=... could be set by anyone sending a link,
 * and is a classic way to bounce users to another site after they log in.
 */
type ReturnState = { from?: unknown } | null;

/** Router state to pass along when redirecting to /login. */
export function rememberPage(location: Location) {
  return { from: location.pathname + location.search };
}

/** Where to go after logging in: the remembered page, or the start page. */
export function pageToReturnTo(location: Location): string {
  const from = (location.state as ReturnState)?.from;
  // Only paths within this app
  if (
    typeof from === "string" &&
    from.startsWith("/") &&
    !from.startsWith("//")
  ) {
    return from;
  }
  return "/";
}
