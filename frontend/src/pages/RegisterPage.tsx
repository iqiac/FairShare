import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";
import { api } from "../api/client";
import { errorMessage } from "../api/errors";
import { startSession, useEnterApp } from "../auth/session";
import { AuthPage } from "../components/AuthPage";
import { ErrorText } from "../components/ErrorText";
import { SubmitButton } from "../components/SubmitButton";
import { TextField } from "../components/TextField";

export function RegisterPage() {
  const enterApp = useEnterApp();
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [passwordRepeat, setPasswordRepeat] = useState("");

  const register = useMutation({
    mutationFn: async () => {
      if (password !== passwordRepeat) throw new Error("Passwords don't match");

      const { error } = await api.POST("/api/auth/register", {
        body: { username, email, password },
      });
      if (error) throw new Error(errorMessage(error, "Registration failed"));

      // Log straight in, so the user doesn't type everything twice
      return startSession(username, password);
    },
    onSuccess: enterApp,
  });

  return (
    <AuthPage title="Create an account">
      <form
        onSubmit={(event) => {
          event.preventDefault();
          register.mutate();
        }}
        className="flex flex-col gap-3"
      >
        <TextField
          value={username}
          onChange={(event) => setUsername(event.target.value)}
          placeholder="Username"
          autoComplete="username"
          required
        />
        <TextField
          type="email"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          placeholder="Email"
          autoComplete="email"
          required
        />
        <TextField
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          placeholder="Password"
          autoComplete="new-password"
          required
        />
        <TextField
          type="password"
          value={passwordRepeat}
          onChange={(event) => setPasswordRepeat(event.target.value)}
          placeholder="Repeat password"
          autoComplete="new-password"
          required
        />
        <ErrorText error={register.error} />
        <SubmitButton
          pending={register.isPending}
          pendingText="Creating account..."
        >
          Create account
        </SubmitButton>
      </form>

      <p className="mt-4 text-sm text-gray-600">
        Already have an account?{" "}
        <Link to="/login" className="underline">
          Log in
        </Link>
      </p>
    </AuthPage>
  );
}
