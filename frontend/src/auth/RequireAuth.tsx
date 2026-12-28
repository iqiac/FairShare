import { Navigate, Outlet, useLocation } from "react-router";
import { Loading } from "../components/Loading";
import { ServerError } from "../components/ServerError";
import { rememberPage } from "./returnTo";
import { useCurrentUser } from "./useCurrentUser";

/** Wraps every page that needs a logged-in user. */
export function RequireAuth() {
  const { data: user, isPending, isError, refetch } = useCurrentUser();
  const location = useLocation();

  if (isPending) return <Loading />;
  // Unknown, not logged out: don't send someone with a valid session to /login
  if (isError) return <ServerError onRetry={() => refetch()} />;
  // Remember this page, so logging in leads back here
  if (!user)
    return <Navigate to="/login" replace state={rememberPage(location)} />;

  return <Outlet />; // The matched child page
}
