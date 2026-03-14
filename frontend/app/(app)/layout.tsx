import { AppShell } from "@/components/app-shell";
import { RequireSession } from "@/lib/session";

export default function AuthenticatedLayout({
  children
}: {
  children: React.ReactNode;
}) {
  return (
    <AppShell>
      <RequireSession>{children}</RequireSession>
    </AppShell>
  );
}
