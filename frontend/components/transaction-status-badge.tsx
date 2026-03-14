import type { PaymentStatus } from "@expense-manager/contracts";

import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/classnames";
import { formatTransactionStatus } from "@/lib/transactions";

const STATUS_STYLES: Record<string, string> = {
  saved: "border-slate-200 bg-slate-50 text-slate-600",
  paid: "border-emerald-200 bg-emerald-50 text-emerald-700",
  pending: "border-amber-200 bg-amber-50 text-amber-700",
  due_soon: "border-orange-200 bg-orange-50 text-orange-700",
  overdue: "border-rose-200 bg-rose-50 text-rose-700",
};

export function TransactionStatusBadge({
  status,
  className,
}: {
  status?: PaymentStatus | null;
  className?: string;
}) {
  const normalizedStatus = status ?? "saved";

  return (
    <Badge
      className={cn(
        STATUS_STYLES[normalizedStatus] ?? STATUS_STYLES.saved,
        className,
      )}
    >
      {formatTransactionStatus(normalizedStatus)}
    </Badge>
  );
}
