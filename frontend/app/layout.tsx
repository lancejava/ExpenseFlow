import type { Metadata, Viewport } from "next";
import "./globals.css";

import { SessionProvider } from "@/lib/session";

export const metadata: Metadata = {
  title: {
    default: "ExpenseFlow",
    template: "%s | ExpenseFlow"
  },
  description: "Privacy-first, bankless expense ingestion with review-before-save and structured Excel export.",
  applicationName: "ExpenseFlow",
  appleWebApp: {
    capable: true,
    statusBarStyle: "default",
    title: "ExpenseFlow"
  },
  manifest: "/manifest.webmanifest"
};

export const viewport: Viewport = {
  themeColor: "#fafafa"
};

export default function RootLayout({
  children
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body suppressHydrationWarning>
        <SessionProvider>{children}</SessionProvider>
      </body>
    </html>
  );
}
