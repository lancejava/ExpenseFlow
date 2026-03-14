"use client";

import { useEffect, useState } from "react";
import { Database, Download, Palette, Shield, Tag, User } from "lucide-react";

import type { Category } from "@expense-manager/contracts";

import { PageHeader } from "@/components/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { listCategories } from "@/lib/api/expense-manager";
import { useSession } from "@/lib/session";

export function SettingsScreen() {
  const [categories, setCategories] = useState<Category[]>([]);
  const [loadingCategories, setLoadingCategories] = useState(true);
  const { signOut, user } = useSession();

  useEffect(() => {
    let cancelled = false;

    async function loadCategories() {
      setLoadingCategories(true);
      try {
        const response = await listCategories();
        if (!cancelled) {
          setCategories(response);
        }
      } finally {
        if (!cancelled) {
          setLoadingCategories(false);
        }
      }
    }

    void loadCategories();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div>
      <PageHeader
        title="Settings"
        subtitle="Account settings, categories, privacy controls, and export preferences."
      />

      <div className="grid grid-cols-1 gap-6 px-4 pb-8 lg:grid-cols-[0.82fr_1.18fr] lg:px-8">
        <Card className="h-fit p-4">
          <nav className="space-y-1 text-sm">
            {[
              { label: "Account", icon: User },
              { label: "Categories", icon: Tag },
              { label: "Export Preferences", icon: Download },
              { label: "Storage", icon: Database },
              { label: "Privacy", icon: Shield },
              { label: "Appearance", icon: Palette }
            ].map(({ label, icon: Icon }) => (
              <a
                className="flex items-center gap-3 rounded-2xl px-3 py-3 text-foreground/75 transition hover:bg-secondary hover:text-foreground"
                href={`#${label.toLowerCase().replace(" ", "-")}`}
                key={label}
              >
                <Icon className="h-4 w-4" />
                <span>{label}</span>
              </a>
            ))}
          </nav>
        </Card>

        <div className="space-y-6">
          <Card className="p-6" id="account">
            <h2 className="text-base font-semibold">Account</h2>
            <div className="mt-5 grid gap-4">
              <Field
                label="Display name"
                defaultValue={user?.display_name ?? ""}
                placeholder="Add your name"
              />
              <Field
                label="Email"
                defaultValue={user?.email ?? ""}
                placeholder="Add your email"
                type="email"
              />
              <Field label="Default currency" as="select" defaultValue="USD" options={["USD", "EUR", "GBP", "CAD"]} />
              <div className="flex flex-wrap gap-3">
                <Button className="w-fit" disabled>Save account settings</Button>
                <Button className="w-fit" variant="outline" onClick={() => void signOut()}>
                  Sign out
                </Button>
              </div>
            </div>
          </Card>

          <Card className="p-6" id="categories">
            <h2 className="text-base font-semibold">Category management</h2>
            <p className="mt-2 text-sm text-muted-foreground">
              System categories are served by the backend so review, records, exports, and categorization stay aligned.
            </p>
            <div className="mt-4 flex flex-wrap gap-2">
              {loadingCategories ? (
                <span className="text-sm text-muted-foreground">Loading categories...</span>
              ) : (
                categories.map((category) => (
                  <Badge key={category.id}>{category.label}</Badge>
                ))
              )}
            </div>
          </Card>

          <Card className="p-6" id="export-preferences">
            <h2 className="text-base font-semibold">Export preferences</h2>
            <div className="mt-5 grid gap-4 sm:grid-cols-2">
              <Field label="Default export type" as="select" defaultValue="Budgeting" options={["Budgeting", "Reimbursement", "Bookkeeping", "Tax workflow"]} />
              <Field label="Workbook naming pattern" defaultValue="expense-export-{date}" />
            </div>
          </Card>

          <Card className="p-6" id="storage">
            <h2 className="text-base font-semibold">Storage & documents</h2>
            <div className="mt-4 space-y-3 text-sm text-muted-foreground">
              <p>Storage backend foundation is prepared for Supabase Storage.</p>
              <p>Documents remain first-class source material linked to canonical records.</p>
            </div>
          </Card>

          <Card className="p-6" id="privacy">
            <h2 className="text-base font-semibold">Privacy controls</h2>
            <div className="mt-4 flex flex-wrap gap-2">
              <Badge>No bank connection</Badge>
              <Badge>Review before save</Badge>
              <Badge>Deterministic extraction first</Badge>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}

function Field({
  label,
  defaultValue,
  placeholder,
  type = "text",
  as = "input",
  options = []
}: {
  label: string;
  defaultValue?: string;
  placeholder?: string;
  type?: string;
  as?: "input" | "select";
  options?: string[];
}) {
  return (
    <label className="grid gap-2">
      <span className="text-sm font-medium">{label}</span>
      {as === "select" ? (
        <select className="h-11 rounded-2xl border border-input bg-white px-3 outline-none transition focus:border-primary" defaultValue={defaultValue}>
          {options.map((option) => (
            <option key={option} value={option}>
              {option}
            </option>
          ))}
        </select>
      ) : (
        <input
          className="h-11 rounded-2xl border border-input bg-white px-3 outline-none transition focus:border-primary"
          defaultValue={defaultValue}
          placeholder={placeholder}
          type={type}
        />
      )}
    </label>
  );
}
