import { NETWORK_ERROR, SERVER_ERROR, errorMessage } from "./errors";

/** The session is gone (expired. logged out elsewhere, account deactivated). */
export class UnauthorizedError extends Error {
  constructor() {
    super("Your session has expired. Please log in again.");
  }
}

type ApiResult<T> = { data?: T; error?: unknown; response: Response };

/**
 * Await an API call and return its data, or throw an error fit for the user.
 *
 * openapi-fetch never throws on HTTP errors; it returns them. This turns them
 * into exceptions, which is what TanStack Query expects from a failed request,
 * and marks 401s so the query client can log the user out.
 *
 *   const groups = await request(api.GET("/api/groups"));
 */
export async function request<T>(call: Promise<ApiResult<T>>): Promise<T> {
  // fetch itself rejects only when no response arrived at all
  const { data, error, response } = await call.catch(() => {
    throw new Error(NETWORK_ERROR);
  });

  if (response.status === 401) throw new UnauthorizedError();
  if (!response.ok) throw new Error(errorMessage(error, SERVER_ERROR));
  return data as T; // undefined for 204 No Content
}
