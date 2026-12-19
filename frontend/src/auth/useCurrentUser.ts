import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

export const currentUserKey = ["me"] as const;

/**
 * Who is logged in, according to the server.
 *
 * The session cookie is HttpOnly, so the app can't inspect it.
 * It asks GET /users/me instead: the user means logged in, null means not.
 * A 401 is a normal state here, not an error.
 */
export function useCurrentUser() {
  return useQuery({
    queryKey: currentUserKey,
    queryFn: async () => {
      const { data, response } = await api.GET("/api/users/me");
      if (response.status === 401) return null;
      if (!data) throw new Error("Unexpected response: ${response.status}");
      return data;
    },
    retry: false, // A 401 won't turn into a 200 by asking again
  });
}
