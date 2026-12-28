import {
  type QueryClient,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";
import { useLocation, useNavigate } from "react-router";
import { api, type User } from "../api/client";
import { NETWORK_ERROR, SERVER_ERROR } from "../api/errors";
import { request } from "../api/request";
import { pageToReturnTo } from "./returnTo";
import { currentUserKey } from "./useCurrentUser";

/**
 * Log in via the session cookie. Resolves to the user, throws on failure.
 *
 * Not built on request(): there a 401 means "session expired", here it means
 * "wrong password".
 */
export async function startSession(
  identifier: string,
  password: string,
): Promise<User> {
  // fetch itself rejects only when no response arrived at all (offline, server down)
  const { data, response } = await api
    .POST("/api/auth/session", { body: { identifier, password } })
    .catch(() => {
      throw new Error(NETWORK_ERROR);
    });

  if (data) return data;
  // Only a 401 means wrong credentials; anything else is the server's fault
  if (response.status === 401)
    throw new Error("Wrong username, email or password");
  throw new Error(SERVER_ERROR);
}

/**
 * What to do once someone is logged in: remember them, then open the page
 * they originally wanted, or the start page.
 */
export function useEnterApp() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const location = useLocation();

  return (user: User) => {
    // The server already told us who they are, so no need to ask /users/me
    queryClient.setQueryData(currentUserKey, user);
    navigate(pageToReturnTo(location), { replace: true });
  };
}

/** Forget the logged-in user and everything cached for them. */
export function clearSession(queryClient: QueryClient) {
  // Drop all other cached data, so the next user can't see it
  queryClient.removeQueries({
    predicate: (query) => query.queryKey[0] !== currentUserKey[0],
  });
  // No user anymore: RequireAuth sends the browser to /login
  queryClient.setQueryData(currentUserKey, null);
}

export function useLogout() {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  return useMutation({
    // Through request(), so a failed logout fails visibly instead of looking
    // logged out while the cookie lives on. A 401 (session already expired)
    // logs out app-wide like any other.
    mutationFn: () => request(api.POST("/api/auth/logout")),
    onSuccess: () => {
      clearSession(queryClient);
      // Straight to /login without remembering this page: whoever logs in
      // next may be someone else, for whom this page means nothing
      navigate("/login", { replace: true });
    },
  });
}
