"use client";

import type { ComponentType, FormEvent } from "react";
import { useState } from "react";
import { ArrowRight, Lock, Mail, User2, WalletCards } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { GuestOnly, useSession } from "@/lib/session";

type AuthMode = "login" | "register";

export default function LoginPage() {
  return (
    <GuestOnly>
      <LoginScreen />
    </GuestOnly>
  );
}

function LoginScreen() {
  const { signIn, signUp } = useSession();
  const [mode, setMode] = useState<AuthMode>("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      if (mode === "login") {
        await signIn({ email, password });
      } else {
        await signUp({
          email,
          password,
          display_name: displayName.trim() || null,
        });
      }
      window.location.assign("/dashboard");
    } catch (submitError) {
      setError(
        submitError instanceof Error ? submitError.message : "We couldn't start your session.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-background page-surface">
      <div className="mx-auto grid min-h-screen max-w-6xl items-center gap-8 px-4 py-10 lg:grid-cols-[1.08fr_0.92fr] lg:px-8">
        <div className="space-y-6">
          <div className="inline-flex items-center gap-3 rounded-full border border-border bg-white/80 px-4 py-2 text-sm text-muted-foreground">
            <WalletCards className="h-4 w-4 text-primary" />
            Privacy-first expense workspace
          </div>
          <div>
            <h1 className="max-w-xl text-4xl font-semibold tracking-tight sm:text-5xl">
              Review-first expense management for every signed-in workspace.
            </h1>
            <p className="mt-4 max-w-xl text-base leading-7 text-muted-foreground">
              Local accounts, user-scoped documents, and clean exports are now built into the app
              foundation without changing the product experience you already have.
            </p>
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            {[
              ["User-scoped files", "Documents and exports stay isolated per account."],
              ["Saved sessions", "Cookie-based sign-in keeps the browser flow simple."],
              ["Postgres-ready core", "Local dev works now and stays compatible later."],
            ].map(([title, copy]) => (
              <Card className="p-5" key={title}>
                <div className="text-sm font-semibold">{title}</div>
                <div className="mt-2 text-sm leading-6 text-muted-foreground">{copy}</div>
              </Card>
            ))}
          </div>
        </div>

        <Card className="border-border/80 bg-white/95 p-6 shadow-sm sm:p-8">
          <div className="flex items-center justify-between gap-3">
            <div>
              <h2 className="text-2xl font-semibold tracking-tight">
                {mode === "login" ? "Sign in" : "Create your account"}
              </h2>
              <p className="mt-2 text-sm text-muted-foreground">
                {mode === "login"
                  ? "Use the account you want tied to this browser workspace."
                  : "Start a local multi-user workspace with your own account."}
              </p>
            </div>
            <div className="rounded-full bg-secondary p-3">
              <WalletCards className="h-5 w-5 text-primary" />
            </div>
          </div>

          <div className="mt-6 inline-flex rounded-full border border-border bg-secondary/70 p-1">
            {[
              ["login", "Sign in"],
              ["register", "Register"],
            ].map(([value, label]) => (
              <button
                className={`rounded-full px-4 py-2 text-sm font-medium transition ${
                  mode === value ? "bg-white text-foreground shadow-sm" : "text-muted-foreground"
                }`}
                key={value}
                onClick={() => {
                  setMode(value as AuthMode);
                  setError(null);
                }}
                type="button"
              >
                {label}
              </button>
            ))}
          </div>

          <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
            {mode === "register" ? (
              <Field
                icon={User2}
                label="Display name"
                placeholder="Your name"
                value={displayName}
                onChange={setDisplayName}
              />
            ) : null}
            <Field
              icon={Mail}
              label="Email"
              placeholder="you@example.com"
              type="email"
              value={email}
              onChange={setEmail}
            />
            <Field
              icon={Lock}
              label="Password"
              placeholder="At least 8 characters"
              type="password"
              value={password}
              onChange={setPassword}
            />

            {error ? (
              <div className="rounded-2xl border border-destructive/20 bg-destructive/5 px-4 py-3 text-sm text-destructive">
                {error}
              </div>
            ) : null}

            <Button className="w-full" disabled={submitting} type="submit">
              {submitting
                ? mode === "login"
                  ? "Signing in..."
                  : "Creating account..."
                : mode === "login"
                  ? "Sign in"
                  : "Create account"}
              <ArrowRight className="ml-2 h-4 w-4" />
            </Button>
          </form>
        </Card>
      </div>
    </div>
  );
}

function Field({
  icon: Icon,
  label,
  placeholder,
  type = "text",
  value,
  onChange,
}: {
  icon: ComponentType<{ className?: string }>;
  label: string;
  placeholder: string;
  type?: string;
  value: string;
  onChange: (value: string) => void;
}) {
  return (
    <label className="grid gap-2">
      <span className="text-sm font-medium">{label}</span>
      <div className="relative">
        <Icon className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <input
          className="h-12 w-full rounded-2xl border border-input bg-white px-10 outline-none transition focus:border-primary"
          placeholder={placeholder}
          type={type}
          value={value}
          onChange={(event) => onChange(event.target.value)}
        />
      </div>
    </label>
  );
}
