import { useQuery } from "@tanstack/react-query";
import { Play, Plus, Workflow } from "lucide-react";
import { useState } from "react";
import { byNewest, byText, ListView } from "@/components/list-view";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { workflowsWorkflowsPageMessages } from "@/i18n/messages/workflows-workflows-page";
import { api, type WorkflowRow, type WorkflowRunSummary, type WorkflowsData } from "@/lib/api";
import { href } from "@/lib/router";
import { when } from "@/lib/utils";
import { RunDialog } from "./run-dialog";
import { RunStatusBadge, runSummary } from "./run-status-badge";
import { RunView } from "./run-view";
import { WorkflowEditor } from "./workflow-editor";

export const useWorkflows = () =>
  useQuery({ queryKey: ["workflows"], queryFn: () => api<WorkflowsData>("GET", "/api/workflows") });

/** `#/workflows`: the list and recent runs; `#/workflows/<name>`: its editor;
 * `#/workflows/<name>/<run>`: one run. */
export function WorkflowsPage({ name, run }: { name?: string; run?: string }) {
  const { data, isLoading, error } = useWorkflows();
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  if (name && run) return <RunView key={run} workflow={name} runId={run} />;
  if (name) return <WorkflowEditor key={name} name={name} data={data} />;
  return <WorkflowList data={data} />;
}

function WorkflowList({ data }: { data: WorkflowsData }) {
  const t = useT(workflowsWorkflowsPageMessages);
  const tc = useT(commonMessages);
  const [view, setView] = useState<"workflows" | "runs">("workflows");
  const [running, setRunning] = useState<WorkflowRow | null>(null);
  return (
    <Page>
      <PageHeader
        title={t("title")}
        description={t("description")}
        actions={
          data.may_edit ? (
            <Button asChild>
              <a href={href("workflows", "new")}>
                <Plus /> {t("newWorkflow")}
              </a>
            </Button>
          ) : null
        }
      />
      <Tabs value={view} onValueChange={(v) => setView(v as "workflows" | "runs")} className="mb-4">
        <TabsList>
          <TabsTrigger value="workflows">{t("tabWorkflows")}</TabsTrigger>
          <TabsTrigger value="runs">{t("tabRuns")}</TabsTrigger>
        </TabsList>
      </Tabs>
      {view === "runs" ? (
        <RunList />
      ) : (
        <ListView
          items={data.workflows}
          noun={t("noun")}
          keyOf={(w) => w.id}
          text={(w) => `${w.id} ${w.description}`}
          sorts={[
            { label: tc("name"), compare: byText((w: WorkflowRow) => w.id) },
            { label: t("sortLastRun"), compare: byNewest((w: WorkflowRow) => w.last_run?.created_at ?? null) },
          ]}
          facets={[{ label: t("states"), value: (w) => (w.enabled ? t("on") : t("off")), options: [t("on"), t("off")] }]}
          empty={data.may_edit ? t("emptyEditor") : t("emptyViewer")}
        >
          {(w) => (
            <Card className="p-4">
              <div className="flex items-start gap-3">
                <span className="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted">
                  <Workflow className="size-4" />
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <a className="font-medium hover:underline" href={href("workflows", w.id)}>
                      {w.id}
                    </a>
                    {!w.enabled ? <Badge variant="secondary">{t("off")}</Badge> : null}
                    <Badge variant="outline">{t("steps", { count: w.steps })}</Badge>
                    {w.last_run ? (
                      <a href={href("workflows", w.id, w.last_run.id)} className="flex items-center gap-1 text-xs text-muted-foreground">
                        <RunStatusBadge status={w.last_run.status} /> {when(w.last_run.created_at)}
                      </a>
                    ) : null}
                  </div>
                  {w.description ? <p className="mt-1 line-clamp-2 text-sm text-muted-foreground">{w.description}</p> : null}
                </div>
                {w.may_run ? (
                  <Button size="sm" variant="outline" onClick={() => setRunning(w)}>
                    <Play /> {t("run")}
                  </Button>
                ) : null}
              </div>
            </Card>
          )}
        </ListView>
      )}
      {running ? (
        <RunDialog workflow={running.id} inputs={running.inputs} open onOpenChange={(open) => !open && setRunning(null)} />
      ) : null}
    </Page>
  );
}

export function RunList({ workflow }: { workflow?: string }) {
  const t = useT(workflowsWorkflowsPageMessages);
  const { data, isLoading, error } = useQuery({
    queryKey: ["workflow-runs", workflow ?? ""],
    queryFn: () =>
      api<{ runs: WorkflowRunSummary[] }>("GET", `/api/workflow-runs${workflow ? `?workflow=${encodeURIComponent(workflow)}` : ""}`),
    refetchInterval: 5000,
  });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  if (!data.runs.length) return <p className="text-sm text-muted-foreground">{t("noRuns")}</p>;
  return (
    <Card className="divide-y">
      {data.runs.map((r) => (
        <a key={r.id} href={href("workflows", r.workflow, r.id)} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-2.5 text-sm hover:bg-muted/50">
          <RunStatusBadge status={r.status} />
          {workflow ? null : <span className="font-medium">{r.workflow}</span>}
          <span className="text-muted-foreground">{when(r.created_at)}</span>
          <span className="text-muted-foreground">{t("startedBy", { by: r.started_by, user: r.user })}</span>
          {r.error ? <span className="min-w-0 flex-1 truncate text-destructive">{r.error}</span> : <span className="flex-1" />}
          <span className="tabular-nums text-muted-foreground">{runSummary(r.steps, r.created_at, r.finished_at)}</span>
        </a>
      ))}
    </Card>
  );
}
