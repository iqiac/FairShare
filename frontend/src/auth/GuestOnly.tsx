import { Navigate, Outlet } from "react-router";
import { Loading } from "../components/Loading";
import { ServerError } from "../components/ServerError";
import { useCurrentUser } from "./useCurrentUser";

/** Wraps pages only for logged-out visitors (login, register). The opposite of RequiredAuth */
export function GuestOnly() {
  const { data: user, isPending, isError, refetch } = useCurrentUser();

  if (isPending) return <Loading />;
  // Unknow, not logged out: don't send someone with a valid session to /login
  if (isError) return <ServerError onRetry={() => refetch()} />;
  if (user) return <Navigate to="/" replace />;

  return <Outlet />;
}
