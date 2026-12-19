import { MutationCache, QueryCache, QueryClient } from "@tanstack/react-query";
import { clearSession } from "../auth/session";
import { UnauthorizedError } from "./request";

/**
 * The app's one cache for server data. Used by main.tsx and by tests,
 * so both run with the same behavior.
 */
export function createQueryClient() {
  const queryClient = new QueryClient({
    // Every failed request passes through here: a 401 anywhere means the
    // session is gone, so log out app-wide. RequireAuth then shows /login
    queryCache: new QueryCache({ onError: handleError }),
    mutationCache: new MutationCache({ onError: handleError }),
    defaultOptions: {
      queries: {
        // Retry flaky failures, but a 401 won't fix itself
        retry: (failureCount, error) =>
          !(error instanceof UnauthorizedError) && failureCount < 3,
      },
    },
  });

  function handleError(error: Error) {
    if (error instanceof UnauthorizedError) clearSession(queryClient);
  }

  return queryClient;
}
