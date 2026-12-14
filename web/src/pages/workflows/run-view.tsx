import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ExternalLink, MessagesSquare, RotateCcw, Square } from "lucide-react";
import { useMemo, useState } from "react";
import { toast } from "sonner";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useT } from "@/i18n/i18n";
import { workflowsRunViewMessages } from "@/i18n/messages/workflows-run-view";
import { api, type StepResultDoc, type WorkflowRunDoc, type WorkflowRunSummary } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { go, href } from "@/lib/router";
import { when } from "@/lib/utils";
import { RunStatusBadge, runSummary, stepStatusLabel, took } from "./run-status-badge";
import { WorkflowCanvas, type StepState } from "./workflow-canvas";

const shown = (value: unknown) => (typeof value === "string" ? value : JSON.stringify(value, null, 2));

/** How each step did, by step id: a step inside a loop ran once per item. */
function statesOf(run: WorkflowRunDoc): Record<string, StepState> {
  const states: Record<string, StepState> = {};
  for (const result of Object.values(run.steps)) {
    const state = (states[result.step_id] ??= { status: result.status, done: 0, total: 0 });
    state.total += 1;
    if (result.status === "done") state.done += 1;
    const rank = { failed: 3, waiting: 2, running: 1, done: 0 };
    if (rank[result.status] > rank[state.status]) state.status = result.status;
  }
  return states;
}

/** One run: its steps on the canvas, coloured by how they did, and what each was
 * given and answered. Refreshes while it goes on. */
export function RunView({ workflow, runId }: { workflow: string; runId: string }) {
  const t = useT(workflowsRunViewMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const [selected, setSelected] = useState<string | null>(null);
  const { data, isLoading, error } = useQuery({
    queryKey: ["workflow-run", runId],
    queryFn: () => api<{ run: WorkflowRunDoc; called: WorkflowRunSummary[] }>("GET", `/api/workflow-runs/${encodeURIComponent(runId)}`),
    refetchInterval: (query) => {
      const run = query.state.data?.run;
      return run && (run.status === "running" || run.status === "waiting") ? 1500 : false;
    },
  });
  const states = useMemo(() => (data ? statesOf(data.run) : {}), [data]);
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["workflow-run", runId] });
  const act = useMutation({
    mutationFn: async ({ action, from }: { action: "stop" | "restart" | "again"; from?: string }) => {
      const path = `/api/workflow-runs/${encodeURIComponent(runId)}/${action}`;
      if (action === "restart") return api("POST", path, { from_step: from ?? null });
      return api<{ run?: WorkflowRunSummary }>("POST", path, action === "again" ? {} : undefined);
    },
    onSuccess: (result, { action }) => {
      const again = (result as { run?: WorkflowRunSummary } | undefined)?.run;
      if (action === "again" && again) go("workflows", workflow, again.id);
      else void refresh();
    },
    onError: (e) => toast.error(e.message),
  });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  const { run, called } = data;
  const going = run.status === "running" || run.status === "waiting";
  const mine = run.mine;
  const results = Object.values(run.steps).filter((r) => r.step_id === selected);
  return (
    <Page className="max-w-[1600px]">
      <PageHeader
        title={
          <span className="inline-flex items-center gap-2">
            <a href={href("workflows", workflow)} aria-label={t("backTo", { workflow })} className="text-muted-foreground hover:text-foreground">
              <ArrowLeft className="size-5" />
            </a>
            {workflow} <RunStatusBadge status={run.status} />
          </span>
        }
        description={t("description", {
          when: when(run.created_at),
          by: run.started_by,
          user: run.user,
          summary: runSummary(Object.keys(run.steps).length, run.created_at, run.finished_at),
        })}
        actions={
          <div className="flex flex-wrap gap-2">
            {run.conversation_id ? (
              <Button asChild variant="outline">
                <a href={href("chat", run.conversation_id)}>
                  <MessagesSquare /> {t("conversation")}
                </a>
              </Button>
            ) : null}
            {going && run.active ? (
              <Button variant="outline" onClick={() => act.mutate({ action: "stop" })}>
                <Square /> {t("stop")}
              </Button>
            ) : null}
            {run.status === "failed" && mine && !run.parent_run_id ? (
              <Button variant="outline" onClick={() => act.mutate({ action: "restart" })}>
                <RotateCcw /> {t("retryFailed")}
              </Button>
            ) : null}
            {!going && mine && !run.parent_run_id ? (
              <Button variant="outline" onClick={() => act.mutate({ action: "again" })}>
                <RotateCcw /> {t("runAgain")}
              </Button>
            ) : null}
          </div>
        }
      />
      {run.error ? <Card className="mb-4 border-destructive/50 p-3 text-sm text-destructive">{run.error}</Card> : null}
      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_420px]">
        <WorkflowCanvas steps={run.definition.steps} layout={run.definition.layout} states={states} selected={selected} onSelect={setSelected} />
        <Card className="h-fit space-y-4 p-4 text-sm">
          {selected ? (
            results.length ? (
              results.map((r) => (
                <StepResultCard
                  key={r.key}
                  result={r}
                  canRestart={!going && mine && !run.parent_run_id}
                  onRestart={async () => {
                    if (await confirm({ title: t("runAgainFromTitle", { step: r.key }), body: t("runAgainFromBody"), action: t("runAgain") }))
                      act.mutate({ action: "restart", from: r.key });
                  }}
                />
              ))
            ) : (
              <p className="text-muted-foreground">{t("notRun")}</p>
            )
          ) : (
            <>
              <div>
                <div className="mb-1 font-medium">{t("inputs")}</div>
                <pre className="max-h-48 overflow-auto rounded bg-muted p-2 text-xs">{shown(run.inputs)}</pre>
              </div>
              {run.status === "done" ? (
                <div>
                  <div className="mb-1 font-medium">{t("result")}</div>
                  <pre className="max-h-72 overflow-auto whitespace-pre-wrap rounded bg-muted p-2 text-xs">{shown(run.output)}</pre>
                </div>
              ) : null}
              {called.length ? (
                <div>
                  <div className="mb-1 font-medium">{t("workflowsItRan")}</div>
                  {called.map((c) => (
                    <a key={c.id} href={href("workflows", c.workflow, c.id)} className="flex items-center gap-2 py-1 hover:underline">
                      <RunStatusBadge status={c.status} /> {c.workflow}
                    </a>
                  ))}
                </div>
              ) : null}
              <p className="text-muted-foreground">{t("clickStep")}</p>
            </>
          )}
        </Card>
      </div>
    </Page>
  );
}

function StepResultCard({ result: r, canRestart, onRestart }: { result: StepResultDoc; canRestart: boolean; onRestart: () => void }) {
  const t = useT(workflowsRunViewMessages);
  return (
    <div className="space-y-2 border-b pb-4 last:border-0 last:pb-0">
      <div className="flex flex-wrap items-center gap-2">
        <code className="text-xs">{r.key}</code>
        <Badge variant={r.status === "done" ? "success" : r.status === "failed" ? "destructive" : "secondary"}>{stepStatusLabel(r.status)}</Badge>
        {r.attempts > 1 ? <Badge variant="outline">{t("attempt", { count: r.attempts })}</Badge> : null}
        <span className="text-xs text-muted-foreground">{took(r.started_at, r.finished_at)}</span>
        <span className="flex-1" />
        {canRestart ? (
          <Button size="sm" variant="ghost" onClick={onRestart}>
            <RotateCcw /> {t("fromHere")}
          </Button>
        ) : null}
      </div>
      {r.error ? <p className="text-destructive">{r.error}</p> : null}
      {r.input !== null && r.input !== undefined ? (
        <details>
          <summary className="cursor-pointer text-muted-foreground">{t("given")}</summary>
          <pre className="mt-1 max-h-60 overflow-auto whitespace-pre-wrap rounded bg-muted p-2 text-xs">{shown(r.input)}</pre>
        </details>
      ) : null}
      {r.output !== null && r.output !== undefined ? (
        <div>
          <div className="text-muted-foreground">{t("answered")}</div>
          <pre className="mt-1 max-h-72 overflow-auto whitespace-pre-wrap rounded bg-muted p-2 text-xs">{shown(r.output)}</pre>
        </div>
      ) : null}
      <div className="flex flex-wrap gap-3 text-xs">
        {r.conversation_id ? (
          <a className="inline-flex items-center gap-1 hover:underline" href={href("chat", r.conversation_id)}>
            <MessagesSquare className="size-3" /> {t("agentsTurn")}
          </a>
        ) : null}
        {r.run_id ? (
          <a className="inline-flex items-center gap-1 hover:underline" href={href("workflows", String((r.input as { workflow?: string } | null)?.workflow ?? ""), r.run_id)}>
            <ExternalLink className="size-3" /> {t("itsRun")}
          </a>
        ) : null}
      </div>
    </div>
  );
}
