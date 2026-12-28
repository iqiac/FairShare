import { Navigate, Outlet, useLocation } from "react-router";
import { Loading } from "../components/Loading";
import { ServerError } from "../components/ServerError";
import { pageToReturnTo } from "./returnTo";
import { useCurrentUser } from "./useCurrentUser";

/** Wraps pages only for logged-out visitors (login, register). The opposite of RequiredAuth */
export function GuestOnly() {
  const { data: user, isPending, isError, refetch } = useCurrentUser();
  const location = useLocation();

  if (isPending) return <Loading />;
  // Unknow, not logged out: don't send someone with a valid session to /login
  if (isError) return <ServerError onRetry={() => refetch()} />;
  if (user) return <Navigate to={pageToReturnTo(location)} replace />;

  return <Outlet />;
}
