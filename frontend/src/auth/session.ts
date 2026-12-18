import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import { api, type User } from "../api/client";
import { NETWORK_ERROR, SERVER_ERROR } from "../api/errors.ts";
import { currentUserKey } from "./useCurrentUser";

/** Log in via session cookie. Resolves to the user, throws on failure. */
export async function startSession(
  identifier: string,
  password: string,
): Promise<User> {
  // fetch itself rejects only when no response arrived at all (offline, server down)
  const { data, response } = await api
    .POST("/api/auth/session", {
      body: { identifier, password },
    })
    .catch(() => {
      throw new Error(NETWORK_ERROR);
    });

  if (data) return data;
  // Only a 401 means wrong credentials; anything else is the server's fault
  if (response.status === 401)
    throw new Error("Wrong username, email or password");
  throw new Error(SERVER_ERROR);
}

/** What to do once someone is logged in: remember them, then open the app */
export function useEnterApp() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  return (user: User) => {
    // The server already told us who they are, no need to ask /users/me
    queryClient.setQueryData(currentUserKey, user);
    navigate("/", { replace: true });
  };
}

export function useLogout() {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: () => api.POST("/api/auth/logout"),
    onSuccess: () => {
      // Drop everything cached for this user, so the next one can't see it
      queryClient.removeQueries({
        predicate: (query) => query.queryKey[0] !== currentUserKey[0],
      });
      // No user anymore: RequireAuth sends the browser to /login
      queryClient.setQueryData(currentUserKey, null);
    },
  });
}
