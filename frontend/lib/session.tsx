"use client";

import type { LoginRequest, RegisterRequest, SessionResponse } from "@expense-manager/contracts";
import { createContext, startTransition, useContext, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";

import { getSession, login, logout, register } from "@/lib/api/expense-manager";

interface SessionContextValue {
  user: SessionResponse["user"] | null;
  expiresAt: string | null;
  loading: boolean;
  refreshSession: () => Promise<void>;
  signIn: (payload: LoginRequest) => Promise<void>;
  signUp: (payload: RegisterRequest) => Promise<void>;
  signOut: () => Promise<void>;
}

const SessionContext = createContext<SessionContextValue | null>(null);

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<SessionResponse["user"] | null>(null);
  const [expiresAt, setExpiresAt] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  async function refreshSession() {
    try {
      const session = await getSession();
      setUser(session.user ?? null);
      setExpiresAt(session.expires_at ?? null);
    } catch (error) {
      console.error("Unable to load session.", error);
      setUser(null);
      setExpiresAt(null);
    } finally {
      setLoading(false);
    }
  }

  async function signIn(payload: LoginRequest) {
    const session = await login(payload);
    setUser(session.user ?? null);
    setExpiresAt(session.expires_at ?? null);
  }

  async function signUp(payload: RegisterRequest) {
    const session = await register(payload);
    setUser(session.user ?? null);
    setExpiresAt(session.expires_at ?? null);
  }

  async function signOut() {
    try {
      await logout();
    } catch (error) {
      console.error("Unable to complete sign out with the API.", error);
    } finally {
      setUser(null);
      setExpiresAt(null);
    }
  }

  useEffect(() => {
    void refreshSession();
  }, []);

  const value = useMemo(
    () => ({
      user,
      expiresAt,
      loading,
      refreshSession,
      signIn,
      signUp,
      signOut,
    }),
    [expiresAt, loading, user],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession() {
  const context = useContext(SessionContext);
  if (context === null) {
    throw new Error("useSession must be used within a SessionProvider.");
  }
  return context;
}

export function RequireSession({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const { loading, user } = useSession();

  useEffect(() => {
    if (!loading && !user) {
      startTransition(() => {
        router.replace("/login");
      });
    }
  }, [loading, router, user]);

  if (loading || !user) {
    return (
      <div className="px-4 py-16 lg:px-8">
        <div className="rounded-3xl border border-border bg-card px-6 py-12 text-center text-sm text-muted-foreground">
          Loading your workspace...
        </div>
      </div>
    );
  }

  return <>{children}</>;
}

export function GuestOnly({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const { loading, user } = useSession();

  useEffect(() => {
    if (!loading && user) {
      startTransition(() => {
        router.replace("/dashboard");
      });
    }
  }, [loading, router, user]);

  if (loading) {
    return (
      <div className="px-4 py-16 lg:px-8">
        <div className="rounded-3xl border border-border bg-card px-6 py-12 text-center text-sm text-muted-foreground">
          Loading your workspace...
        </div>
      </div>
    );
  }

  if (user) {
    return (
      <div className="min-h-screen bg-background page-surface">
        <div className="mx-auto flex min-h-screen max-w-6xl items-center justify-center px-4 py-10 lg:px-8">
          <div className="rounded-3xl border border-border bg-card px-6 py-12 text-center text-sm text-muted-foreground">
            Redirecting to your workspace...
          </div>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
