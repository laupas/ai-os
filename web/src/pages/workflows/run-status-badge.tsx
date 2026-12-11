import { Loader2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { RunStatus } from "@/lib/api";

const VARIANT = {
  running: "secondary",
  waiting: "warning",
  done: "success",
  failed: "destructive",
  cancelled: "outline",
} as const;

const LABEL: Record<RunStatus, string> = {
  running: "running",
  waiting: "waiting for an answer",
  done: "done",
  failed: "failed",
  cancelled: "stopped",
};

export function RunStatusBadge({ status }: { status: RunStatus }) {
  return (
    <Badge variant={VARIANT[status]} className="gap-1">
      {status === "running" ? <Loader2 className="size-3 animate-spin" /> : null}
      {LABEL[status]}
    </Badge>
  );
}

export const dollars = (n: number) => (n ? `$${n.toFixed(n < 1 ? 3 : 2)}` : "–");
