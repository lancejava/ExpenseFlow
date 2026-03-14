"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  CalendarDays,
  Download,
  LayoutDashboard,
  LogOut,
  Receipt,
  Settings,
  Upload,
  WalletCards
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/classnames";
import { useSession } from "@/lib/session";

const navigation = [
  { name: "Dashboard", href: "/dashboard", icon: LayoutDashboard, mobileName: "Home", mobileVisible: true },
  { name: "Upload", href: "/upload", icon: Upload, mobileName: "Upload", mobileVisible: true },
  { name: "Transactions", href: "/records", icon: Receipt, mobileName: "Activity", mobileVisible: true },
  { name: "Bills", href: "/bills", icon: CalendarDays, mobileVisible: false },
  { name: "Analytics", href: "/analytics", icon: BarChart3, mobileVisible: false },
  { name: "Export", href: "/export", icon: Download, mobileVisible: false },
  { name: "Settings", href: "/settings", icon: Settings, mobileName: "More", mobileVisible: true }
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { signOut, user } = useSession();

  return (
    <div className="min-h-screen bg-background page-surface">
      <aside className="hidden lg:fixed lg:inset-y-0 lg:flex lg:w-72 lg:flex-col">
        <div className="flex grow flex-col gap-8 overflow-y-auto border-r border-sidebar-border bg-sidebar px-6 py-8">
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-primary text-primary-foreground">
              <WalletCards className="h-6 w-6" />
            </div>
            <div>
              <div className="text-lg font-semibold tracking-tight">ExpenseFlow</div>
              <div className="text-xs text-muted-foreground">Bankless expense OS</div>
            </div>
          </div>

          <nav className="flex flex-1 flex-col gap-2">
            {navigation.map((item) => {
              const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={cn(
                    "flex items-center gap-3 rounded-2xl px-4 py-3 text-sm font-medium transition-colors",
                    active
                      ? "bg-primary text-primary-foreground shadow-sm"
                      : "text-foreground/70 hover:bg-secondary hover:text-foreground"
                  )}
                >
                  <item.icon className="h-5 w-5" />
                  <span>{item.name}</span>
                </Link>
              );
            })}
          </nav>

          <div className="rounded-3xl border border-border bg-secondary p-4">
            <div className="text-sm font-semibold">Privacy-first foundation</div>
            <div className="mt-1 text-xs leading-5 text-muted-foreground">
              Documents, review, canonical records, and export stay explicit from day one.
            </div>
          </div>

          {user ? (
            <div className="rounded-3xl border border-border bg-white p-4">
              <div className="text-sm font-semibold">{user.display_name || "Signed in"}</div>
              <div className="mt-1 truncate text-xs text-muted-foreground">{user.email}</div>
              <Button
                className="mt-4 w-full"
                size="sm"
                variant="outline"
                onClick={() => void signOut()}
              >
                <LogOut className="mr-2 h-4 w-4" />
                Sign out
              </Button>
            </div>
          ) : null}
        </div>
      </aside>

      <nav className="fixed bottom-0 left-0 right-0 z-50 border-t border-border bg-white/95 px-2 py-2 backdrop-blur lg:hidden">
        <div className="grid grid-cols-4 gap-1">
          {navigation.filter((item) => item.mobileVisible).map((item) => {
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex flex-col items-center gap-1 rounded-2xl px-2 py-2 text-[11px] font-medium transition-colors",
                  active ? "bg-primary/10 text-primary" : "text-muted-foreground"
                )}
              >
                <item.icon className="h-5 w-5" />
                <span>{item.mobileName ?? item.name}</span>
              </Link>
            );
          })}
        </div>
      </nav>

      <div className="lg:pl-72">
        <main className="pb-24 lg:pb-8">{children}</main>
      </div>
    </div>
  );
}
