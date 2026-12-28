import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useLocation } from "react-router";
import { api } from "../api/client";
import { request } from "../api/request";
import { startSession, useEnterApp } from "../auth/session";
import { AuthPage } from "../components/AuthPage";
import { ErrorText } from "../components/ErrorText";
import { Form } from "../components/Form";
import { SubmitButton } from "../components/SubmitButton";
import { TextField } from "../components/TextField";

export function RegisterPage() {
  const enterApp = useEnterApp();
  const location = useLocation();
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [passwordRepeat, setPasswordRepeat] = useState("");

  const register = useMutation({
    mutationFn: async () => {
      // There's no password reset yet, so a typo here would lock the user out
      if (password !== passwordRepeat) throw new Error("Passwords don't match");

      await request(
        api.POST("/api/auth/register", { body: { username, email, password } }),
      );

      // Log straight in, so the user doesn't type everything twice
      return startSession(username, password);
    },
    onSuccess: enterApp,
  });

  return (
    <AuthPage title="Create an account">
      <Form onSubmit={() => register.mutate()}>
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
      </Form>

      <p className="mt-4 text-sm text-gray-600">
        Already have an account?{" "}
        <Link to="/login" state={location.state} className="underline">
          Log in
        </Link>
      </p>
    </AuthPage>
  );
}
