import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link, Outlet } from "react-router";
import { api } from "./api/client";
import { currentUserKey, useCurrentUser } from "./auth/useCurrentUser";

// Shared frame for every logged-in page: header with logout, page below.
export function AppLayout() {
  const { data: user } = useCurrentUser();
  const queryClient = useQueryClient();

  const logout = useMutation({
    mutationFn: () => api.POST("/auth/logout"),
    onSuccess: () => {
      // Drop everything cached for this user, so the next one can't see it
      queryClient.removeQueries({
        predicate: (query) => query.queryKey[0] !== currentUserKey[0],
      });
      // No user anymore: RequireAuth sends the browser to /login
      queryClient.setQueryData(currentUserKey, null);
    },
  });

  return (
    <div className="mx-auto max-w-2xl p-4">
      <header className="mb-6 flex items-center justify-between">
        <Link to="/" className="text-xl font-bold">
          FairShare
        </Link>
        <div className="flex items-center gap-3 text-sm">
          <span className="text-gray-600">{user?.username}</span>
          <button
            onClick={() => logout.mutate()}
            disabled={logout.isPending}
            className="rounded border px-3 py-1 disabled:opacity-50"
          >
            Log out
          </button>
        </div>
      </header>

      <main>
        <Outlet />
      </main>
    </div>
  );
}
