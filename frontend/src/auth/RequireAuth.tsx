import { Navigate, Outlet } from "react-router";
import { useCurrentUser } from "./useCurrentUser";

/** Wraps every page that needs a logged-in user. */
export function RequireAuth() {
  const { data: user, isPending, isError } = useCurrentUser();

  if (isPending) return <p className="p-4 text-gray-500">Loading...</p>;
  if (isError)
    return (
      <p className="p-4 text-red-600">
        Can't reach the server. Try again later.
      </p>
    );

  if (!user) return <Navigate to="/login" replace />;

  return <Outlet />; // The matched child page
}
