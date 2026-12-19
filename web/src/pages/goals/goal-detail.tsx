import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Bot, CalendarClock, MessagesSquare, Workflow } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Textarea } from "@/components/ui/input";
import { api, GOAL_STATES, type GoalDetail, type GoalLogEntry, type GoalState, type TriggerRun } from "@/lib/api";
import { href } from "@/lib/router";
import { useChangeGoal } from "@/lib/use-goals";
import { cn, when } from "@/lib/utils";
import { useT } from "@/i18n/i18n";
import { goalsPageMessages } from "@/i18n/messages/goals-page";
import { RunOutcomeBadge } from "@/pages/trigger-runs";
import { isOverdue, STATE_TEXT } from "./goal-card";
import { bodyOf, fieldsOf, GoalFields, type GoalFieldValues } from "./goal-fields";

/** One goal: its state, what it waits for, its log with the follow-up checks, and
 * the conversations that belong to it. */
export function GoalDetailPage({ id }: { id: string }) {
  const t = useT(goalsPageMessages);
  const { data, isLoading, error } = useQuery({
    queryKey: ["goal", id],
    queryFn: () => api<GoalDetail>("GET", `/api/goals/${encodeURIComponent(id)}`),
    refetchInterval: 15_000,
  });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error ?? t("notFound")} />;
  return <GoalView key={data.updated_at} goal={data} />;
}

function GoalView({ goal }: { goal: GoalDetail }) {
  const t = useT(goalsPageMessages);
  const queryClient = useQueryClient();
  const change = useChangeGoal();
  const [values, setValues] = useState<GoalFieldValues>(fieldsOf(goal));
  const [note, setNote] = useState("");
  const original = bodyOf(fieldsOf(goal));
  const edited = bodyOf(values);
  // Only what changed, so a field left alone is not rewritten (or logged) again.
  const changed = Object.fromEntries(
    Object.entries(edited).filter(([key, value]) => JSON.stringify(value) !== JSON.stringify(original[key as keyof typeof original])),
  );
  const save = (body: Record<string, unknown>, done?: string) =>
    change.mutate(
      { id: goal.id, change: body },
      {
        onSuccess: () => done && toast.success(done),
        onError: (e) => toast.error((e as Error).message),
      },
    );
  const addNote = async () => {
    try {
      await api("POST", `/api/goals/${encodeURIComponent(goal.id)}/log`, { text: note.trim() });
      setNote("");
      void queryClient.invalidateQueries({ queryKey: ["goal", goal.id] });
      toast.success(t("noteAdded"));
    } catch (error) {
      toast.error((error as Error).message);
    }
  };
  const ended = goal.state === "done" || goal.state === "dropped";
  const overdue = isOverdue(goal);
  return (
    <Page>
      <a href={href("goals")} className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-4" /> {t("backToBoard")}
      </a>
      <PageHeader
        title={goal.title}
        description={`${t("belongsTo", { owner: goal.owner_name })} · ${t("madeBy", { name: goal.created_by_name })}`}
        actions={
          goal.may_change ? (
            ended ? (
              <Button variant="outline" onClick={() => save({ state: "open" })}>
                {t("reopen")}
              </Button>
            ) : (
              <>
                <Button variant="outline" onClick={() => save({ state: "dropped" })}>
                  {t("endDrop")}
                </Button>
                <Button onClick={() => save({ state: "done" })}>{t("endDone")}</Button>
              </>
            )
          ) : null
        }
      />
      <div className="flex flex-wrap items-center gap-2 text-sm">
        {goal.due_on ? <Badge variant={overdue ? "destructive" : "secondary"}>{overdue ? t("overdue", { date: goal.due_on }) : t("due", { date: goal.due_on })}</Badge> : null}
        {goal.waiting_on && goal.state === "waiting" ? (
          <Badge variant="outline">
            {t("waitingOn", { what: goal.waiting_on.on })} · {t("expected", { when: when(goal.waiting_on.expected_at) })}
          </Badge>
        ) : null}
        {goal.next_check_at ? <span className="text-muted-foreground">{t("nextCheck", { when: when(goal.next_check_at) })}</span> : null}
      </div>
      {goal.may_change ? (
        <div role="radiogroup" aria-label={t("state")} className="flex flex-wrap gap-1">
          {GOAL_STATES.map((state: GoalState) => (
            <Button
              key={state}
              role="radio"
              aria-checked={goal.state === state}
              size="sm"
              variant={goal.state === state ? "default" : "outline"}
              onClick={() => goal.state !== state && save({ state }, t("moved", { state: t(STATE_TEXT[state]) }))}
            >
              {t(STATE_TEXT[state])}
            </Button>
          ))}
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">
          {t(STATE_TEXT[goal.state])} · {t("readOnly")}
        </p>
      )}
      <div className="grid gap-4 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div className="space-y-4">
          <section className="space-y-2">
            <h2 className="font-medium">{t("log")}</h2>
            {goal.may_change ? (
              <div className="flex flex-col gap-2 sm:flex-row sm:items-end">
                <Textarea rows={2} value={note} maxLength={4000} placeholder={t("notePlaceholder")} aria-label={t("addNote")} onChange={(e) => setNote(e.target.value)} />
                <Button variant="outline" disabled={!note.trim()} onClick={addNote}>
                  {t("addNote")}
                </Button>
              </div>
            ) : null}
            <GoalLog log={goal.log} runs={goal.runs} />
          </section>
        </div>
        <div className="space-y-4">
          <section className="space-y-2">
            <h2 className="font-medium">{t("conversations")}</h2>
            {goal.conversations.length ? (
              <Card className="divide-y">
                {goal.conversations.map((c) => (
                  <a key={c.id} href={href("chat", c.id)} className="flex items-center gap-2 px-3 py-2 text-sm hover:bg-accent/50">
                    <MessagesSquare className="size-4 shrink-0 text-muted-foreground" />
                    <span className="min-w-0 flex-1 truncate">{c.title || c.id}</span>
                    <span className="shrink-0 text-xs text-muted-foreground">{when(c.updated_at)}</span>
                  </a>
                ))}
              </Card>
            ) : (
              <p className="text-sm text-muted-foreground">{t("noConversations")}</p>
            )}
          </section>
          {goal.may_change ? (
            <section className="space-y-3">
              <h2 className="font-medium">{t("details")}</h2>
              <GoalFields values={values} onChange={setValues} />
              <div className="flex justify-end">
                <Button disabled={!Object.keys(changed).length || !values.title.trim()} onClick={() => save(changed, t("saved"))}>
                  {t("save")}
                </Button>
              </div>
            </section>
          ) : null}
        </div>
      </div>
    </Page>
  );
}

type Line = { at: string; entry?: GoalLogEntry; run?: TriggerRun };

/** The log and the follow-up checks, newest first, each with where it happened. */
function GoalLog({ log, runs }: { log: GoalLogEntry[]; runs: TriggerRun[] }) {
  const t = useT(goalsPageMessages);
  // A check's start is in the log; its run says how it ended, so the run stands for both.
  const lines: Line[] = [
    ...log.filter((e) => e.kind !== "check" || !runs.length).map((entry) => ({ at: entry.at, entry })),
    ...runs.map((run) => ({ at: run.started_at, run })),
  ].sort((a, b) => b.at.localeCompare(a.at));
  return (
    <Card className="divide-y">
      {lines.map((line, i) =>
        line.run ? (
          <div key={`r${line.run.id}`} className="space-y-1 px-3 py-2 text-sm">
            <div className="flex flex-wrap items-center gap-2">
              <RunOutcomeBadge run={line.run} />
              <span className="font-medium">{t("check")}</span>
              <span className="text-xs text-muted-foreground">{when(line.at)}</span>
              {line.run.conversation_id ? <LinkTo to={href("chat", line.run.conversation_id)} icon={<MessagesSquare />} label={t("openConversation")} /> : null}
            </div>
            {line.run.error || line.run.summary ? (
              <p className={cn("text-xs", line.run.error ? "text-destructive" : "text-muted-foreground")}>{line.run.error ?? line.run.summary}</p>
            ) : null}
          </div>
        ) : line.entry ? (
          <div key={`e${i}`} className="space-y-1 px-3 py-2 text-sm">
            <p className="break-words whitespace-pre-wrap">{line.entry.text}</p>
            <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              <span>{when(line.at)}</span>
              <span>
                {line.entry.author === "ai-os"
                  ? t("byAiOs")
                  : line.entry.agent
                    ? t("viaAgent", { name: line.entry.author_name ?? line.entry.author, agent: line.entry.agent })
                    : (line.entry.author_name ?? line.entry.author)}
              </span>
              {line.entry.agent ? <Bot className="size-3" /> : null}
              {line.entry.conversation_id ? <LinkTo to={href("chat", line.entry.conversation_id)} icon={<MessagesSquare />} label={t("openConversation")} /> : null}
              {line.entry.trigger_id && !line.entry.trigger_id.startsWith("goal:") ? (
                <LinkTo to={`${href("chat")}?trigger=${encodeURIComponent(line.entry.trigger_id)}`} icon={<CalendarClock />} label={`${t("openTrigger")} ${line.entry.trigger_id}`} />
              ) : null}
              {line.entry.workflow_run_id && line.entry.workflow ? (
                <LinkTo to={href("workflows", line.entry.workflow, line.entry.workflow_run_id)} icon={<Workflow />} label={t("openWorkflowRun")} />
              ) : null}
            </div>
          </div>
        ) : null,
      )}
    </Card>
  );
}

function LinkTo({ to, icon, label }: { to: string; icon: React.ReactNode; label: string }) {
  return (
    <a href={to} className="inline-flex items-center gap-1 underline-offset-2 hover:underline [&_svg]:size-3">
      {icon}
      {label}
    </a>
  );
}
