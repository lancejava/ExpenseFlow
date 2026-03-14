import type { HTMLAttributes } from "react";

import { cn } from "@/lib/classnames";

export function Card({
  className,
  ...props
}: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "rounded-3xl border border-border bg-card shadow-[0_12px_32px_rgba(15,23,42,0.06)]",
        className
      )}
      {...props}
    />
  );
}
