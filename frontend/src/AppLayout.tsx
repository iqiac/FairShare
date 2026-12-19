import { Link, Outlet } from "react-router";
import { useLogout } from "./auth/session";
import { useCurrentUser } from "./auth/useCurrentUser";
import { ErrorText } from "./components/ErrorText";

/** Shared frame for every logged-in page: header with logout, page below. */
export function AppLayout() {
  const { data: user } = useCurrentUser();
  const logout = useLogout();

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
      <ErrorText error={logout.error} />

      <main>
        <Outlet />
      </main>
    </div>
  );
}
