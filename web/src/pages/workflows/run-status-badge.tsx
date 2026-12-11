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

/** How long from `start` to `end` (or now), as "45s", "3m 05s", "1h 12m". */
export function took(start: string, end: string | null): string {
  const seconds = Math.max(0, Math.round(((end ? Date.parse(end) : Date.now()) - Date.parse(start)) / 1000));
  if (seconds < 60) return `${seconds}s`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ${String(seconds % 60).padStart(2, "0")}s`;
  return `${Math.floor(minutes / 60)}h ${String(minutes % 60).padStart(2, "0")}m`;
}

/** "4 steps · 1m 12s": how much a run did and how long it took (so far). */
export const runSummary = (steps: number, start: string, end: string | null) =>
  `${steps} step${steps === 1 ? "" : "s"} · ${took(start, end)}${end ? "" : " so far"}`;
