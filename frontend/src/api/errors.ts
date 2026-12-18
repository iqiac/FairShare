/**
 * Turn an error body from the API into a message for the user.
 *
 * The backend sends two shapes: `{"detail": "Email already registered"}` for
 * domain errors, and `{"detail": [{"loc": [...], "msg": "..."}]}` for request
 * validation failures (422).
 */
export function errorMessage(error: unknown, fallback: string): string {
  if (typeof error !== "object" || error === null || !("detail" in error)) {
    return fallback;
  }
  const { detail } = error;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) => (typeof item?.msg === "string" ? item.msg : null))
      .filter((msg): msg is string => msg !== null);
    if (messages.length > 0) return messages.join(". ");
  }
  return fallback;
}

export const SERVER_ERROR = "Something went wrong. Please try again.";
export const NETWORK_ERROR = "Can't reach the server. Check your connection.";
