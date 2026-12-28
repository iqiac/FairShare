import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useLocation } from "react-router";
import { startSession, useEnterApp } from "../auth/session";
import { AuthPage } from "../components/AuthPage";
import { ErrorText } from "../components/ErrorText";
import { Form } from "../components/Form";
import { SubmitButton } from "../components/SubmitButton";
import { TextField } from "../components/TextField";

export function LoginPage() {
  const enterApp = useEnterApp();
  const location = useLocation();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");

  const login = useMutation({
    mutationFn: () => startSession(identifier, password),
    onSuccess: enterApp,
  });

  return (
    <AuthPage title="FairShare">
      <Form onSubmit={() => login.mutate()}>
        <TextField
          value={identifier}
          onChange={(event) => setIdentifier(event.target.value)}
          placeholder="Username or email"
          autoComplete="username"
          required
        />
        <TextField
          type="password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          placeholder="Password"
          autoComplete="current-password"
          required
        />

        <ErrorText error={login.error} />
        <SubmitButton pending={login.isPending} pendingText="Logging in...">
          Log in
        </SubmitButton>
      </Form>

      <p className="mt-4 text-sm text-gray-600">
        No account yet?{" "}
        <Link to="/register" state={location.state} className="underline">
          Create one
        </Link>
      </p>
    </AuthPage>
  );
}
