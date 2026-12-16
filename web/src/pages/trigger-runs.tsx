import { useQuery } from "@tanstack/react-query";
import { ErrorBox, Loading } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { api, type Trigger, type TriggerRun } from "@/lib/api";
import { href } from "@/lib/router";
import { when } from "@/lib/utils";
import { useT } from "@/i18n/i18n";
import { triggersPageMessages } from "@/i18n/messages/triggers-page";

type Text = keyof (typeof triggersPageMessages)["en"];

const OUTCOME: Record<string, { label: Text; variant: "secondary" | "success" | "destructive" | "outline" }> = {
  quiet: { label: "runQuiet", variant: "secondary" },
  reported: { label: "runReported", variant: "success" },
  failed: { label: "runFailed", variant: "destructive" },
  skipped: { label: "runSkipped", variant: "outline" },
};

const STARTED: Record<string, Text> = { schedule: "byScheduleShort", webhook: "byWebhookShort", console: "byConsoleShort" };

/** How a run ended, as a badge; one without an outcome is still going (or was cut short). */
export function RunOutcomeBadge({ run }: { run: TriggerRun }) {
  const t = useT(triggersPageMessages);
  const outcome = run.outcome ? OUTCOME[run.outcome] : undefined;
  if (!outcome) return <Badge variant="outline">{t(run.finished_at ? "runUnfinished" : "runRunning")}</Badge>;
  return <Badge variant={outcome.variant}>{t(outcome.label)}</Badge>;
}

/** A trigger's last runs, the latest first: how each started and ended, and where to read it. */
export function TriggerRunList({ trigger }: { trigger: Trigger }) {
  const t = useT(triggersPageMessages);
  const whole = new Intl.NumberFormat();
  const { data, isLoading, error } = useQuery({
    queryKey: ["trigger-runs", trigger.name],
    queryFn: () => api<{ runs: TriggerRun[] }>("GET", `/api/triggers/${encodeURIComponent(trigger.name)}/runs?limit=20`),
    refetchInterval: 5000,
  });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  if (!data.runs.length) return <p className="text-sm text-muted-foreground">{t("noRunsYet")}</p>;
  return (
    <Card className="divide-y">
      {data.runs.map((r) => (
        <div key={r.id} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2 text-sm">
          <RunOutcomeBadge run={r} />
          <span className="text-muted-foreground">{when(r.started_at)}</span>
          <span className="text-muted-foreground">{t(STARTED[r.started_by] ?? "byScheduleShort")}</span>
          {tokenTotal(r) ? <span className="tabular-nums text-muted-foreground">{t("tokensUsed", { count: whole.format(tokenTotal(r)) })}</span> : null}
          {r.conversation_id ? (
            <a className="underline-offset-2 hover:underline" href={href("chat", r.conversation_id)}>
              {t("openConversation")}
            </a>
          ) : null}
          {r.workflow_run_id && trigger.workflow ? (
            <a className="underline-offset-2 hover:underline" href={href("workflows", trigger.workflow, r.workflow_run_id)}>
              {t("openWorkflowRun")}
            </a>
          ) : null}
          {r.error || r.summary ? (
            <p className={r.error ? "basis-full text-destructive" : "basis-full text-muted-foreground"}>{r.error ?? r.summary}</p>
          ) : null}
        </div>
      ))}
    </Card>
  );
}

/** A trigger's last runs in a panel of their own, opened from the trigger's row. */
export function TriggerRunsSheet({ trigger, onClose }: { trigger: Trigger | null; onClose: () => void }) {
  const t = useT(triggersPageMessages);
  return (
    <Sheet open={trigger !== null} onOpenChange={(open) => !open && onClose()}>
      <SheetContent side="right" className="gap-0 p-0">
        {trigger ? (
          <>
            <SheetHeader className="border-b">
              <SheetTitle>{trigger.name}</SheetTitle>
              <SheetDescription>{t("lastRuns")}</SheetDescription>
            </SheetHeader>
            <div className="flex-1 space-y-3 overflow-y-auto p-4">
              {trigger.workflow ? null : (
                <a className="text-sm underline-offset-2 hover:underline" href={`${href("chat")}?trigger=${encodeURIComponent(trigger.name)}`}>
                  {t("itsConversations")}
                </a>
              )}
              <TriggerRunList trigger={trigger} />
            </div>
          </>
        ) : null}
      </SheetContent>
    </Sheet>
  );
}

const tokenTotal = (r: TriggerRun) => r.tokens.input + r.tokens.output + r.tokens.cache_read + r.tokens.cache_write;
