"use client";

import { startTransition, useEffect } from "react";
import { useRouter } from "next/navigation";

import { useSession } from "@/lib/session";

export default function HomePage() {
  const router = useRouter();
  const { loading, user } = useSession();

  useEffect(() => {
    if (loading) {
      return;
    }
    startTransition(() => {
      router.replace(user ? "/dashboard" : "/login");
    });
  }, [loading, router, user]);

  return (
    <div className="px-4 py-16 lg:px-8">
      <div className="rounded-3xl border border-border bg-card px-6 py-12 text-center text-sm text-muted-foreground">
        Loading your workspace...
      </div>
    </div>
  );
}
