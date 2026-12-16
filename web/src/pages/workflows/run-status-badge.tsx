import { Loader2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { tr, useT } from "@/i18n/i18n";
import { workflowsRunStatusBadgeMessages } from "@/i18n/messages/workflows-run-status-badge";
import type { RunStatus, StepStatus } from "@/lib/api";

const VARIANT = {
  running: "secondary",
  waiting: "warning",
  done: "success",
  failed: "destructive",
  cancelled: "outline",
  skipped: "outline",
} as const;

const STEP_LABEL = {
  running: "stepRunning",
  waiting: "stepWaiting",
  done: "stepDone",
  failed: "stepFailed",
} as const satisfies Record<StepStatus, string>;

/** How a step did, in a word ("running", "waiting", ...). */
export const stepStatusLabel = (status: StepStatus): string => tr(workflowsRunStatusBadgeMessages)(STEP_LABEL[status]);

export function RunStatusBadge({ status }: { status: RunStatus }) {
  const t = useT(workflowsRunStatusBadgeMessages);
  return (
    <Badge variant={VARIANT[status]} className="gap-1">
      {status === "running" ? <Loader2 className="size-3 animate-spin" /> : null}
      {t(status)}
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
  tr(workflowsRunStatusBadgeMessages)(end ? "summary" : "summarySoFar", { count: steps, took: took(start, end) });
