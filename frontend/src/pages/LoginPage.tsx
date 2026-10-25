import { useQueryClient, useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Navigate, useNavigate } from "react-router";
import { api } from "../api/client";
import { currentUserKey, useCurrentUser } from "../auth/useCurrentUser";

export function LoginPage() {
  const { data: user } = useCurrentUser();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");

  const login = useMutation({
    mutationFn: async () => {
      const { data, error } = await api.POST("/auth/session", {
        body: { identifier, password },
      });
      if (error) throw new Error("Wrong username, email or password");
      return data;
    },
    onSuccess: (loggedInUser) => {
      // The response already is the user, so no need to ask /users/me again
      queryClient.setQueryData(currentUserKey, loggedInUser);
      navigate("/", { replace: true });
    },
  });

  if (user) return <Navigate to="/" replace />; // Already logged in

  return (
    <main className="mx-auto mt-24 max-w-sm p-4">
      <h1 className="mb-6 text-2xl font-bold">FairShare</h1>

      <form
        onSubmit={(event) => {
          event.preventDefault(); // Stop the browser's own form submission
          login.mutate();
        }}
        className="flex flex-col gap-3"
      >
        <input
          value={identifier}
          onChange={(event) => setIdentifier(event.target.value)}
          placeholder="Username or email"
          autoComplete="username"
          required
          className="rounded border px-3 py-2"
        />
        <input
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          placeholder="Password"
          autoComplete="current-password"
          required
          className="rounded border px-3 py-2"
        />

        {login.isError && (
          <p className="text-sm text-red-600">{login.error.message}</p>
        )}

        <button
          type="submit"
          disabled={login.isPending}
          className="rounded bg-black px-3 py-2 text-white disabled:opacity-50"
        >
          {login.isPending ? "Logging in..." : "Log in"}
        </button>
      </form>
    </main>
  );
}
