import { useQuery } from "@tanstack/react-query";
import { Hint, Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import { api, type ChatAgent, type Goal } from "@/lib/api";
import { useT } from "@/i18n/i18n";
import { goalsPageMessages } from "@/i18n/messages/goals-page";

const ORCHESTRATOR = "orchestrator";

/** A goal's editable fields as the form holds them. */
export interface GoalFieldValues {
  title: string;
  done_when: string;
  due_on: string;
  agent: string;
  next_steps: string;
  waiting_on: string;
  expected_at: string;
}

export function fieldsOf(goal?: Goal): GoalFieldValues {
  return {
    title: goal?.title ?? "",
    done_when: goal?.done_when ?? "",
    due_on: goal?.due_on ?? "",
    agent: goal?.agent ?? "",
    next_steps: (goal?.next_steps ?? []).join("\n"),
    waiting_on: goal?.waiting_on?.on ?? "",
    expected_at: goal?.waiting_on ? localInput(goal.waiting_on.expected_at) : "",
  };
}

/** The request body for these values: every field, so clearing one clears it. */
export function bodyOf(values: GoalFieldValues) {
  const waiting = values.waiting_on.trim() && values.expected_at;
  return {
    title: values.title.trim(),
    done_when: values.done_when.trim(),
    due_on: values.due_on || null,
    agent: values.agent || null,
    next_steps: values.next_steps.split("\n").map((s) => s.trim()).filter(Boolean),
    waiting_on: waiting ? { on: values.waiting_on.trim(), expected_at: new Date(values.expected_at).toISOString() } : null,
  };
}

/** `2026-12-19T09:00:00Z` as a `datetime-local` input wants it, in local time. */
function localInput(iso: string): string {
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function GoalFields({ values, onChange }: { values: GoalFieldValues; onChange: (values: GoalFieldValues) => void }) {
  const t = useT(goalsPageMessages);
  const { data: agents } = useQuery({
    queryKey: ["chat-agents"],
    queryFn: () => api<{ agents: ChatAgent[] }>("GET", "/api/chat/agents"),
  });
  const set = (key: keyof GoalFieldValues) => (e: { target: { value: string } }) => onChange({ ...values, [key]: e.target.value });
  return (
    <div className="space-y-4">
      <div className="space-y-1.5">
        <Label htmlFor="goal-title">{t("goalTitle")}</Label>
        <Input id="goal-title" value={values.title} maxLength={200} placeholder={t("goalTitlePlaceholder")} onChange={set("title")} />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="goal-done">{t("doneWhen")}</Label>
        <Textarea id="goal-done" rows={2} value={values.done_when} maxLength={2000} onChange={set("done_when")} />
        <Hint>{t("doneWhenHint")}</Hint>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor="goal-due">{t("dueOn")}</Label>
          <Input id="goal-due" type="date" value={values.due_on} onChange={set("due_on")} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="goal-agent">{t("agent")}</Label>
          <NativeSelect id="goal-agent" value={values.agent} onChange={set("agent")}>
            <option value="">{t("orchestrator")}</option>
            {(agents?.agents ?? [])
              .filter((a) => a.name !== ORCHESTRATOR)
              .map((a) => (
                <option key={a.name} value={a.name}>
                  {a.name}
                </option>
              ))}
            {values.agent && !(agents?.agents ?? []).some((a) => a.name === values.agent) ? <option value={values.agent}>{values.agent}</option> : null}
          </NativeSelect>
          <Hint>{t("agentHint")}</Hint>
        </div>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="goal-steps">{t("nextSteps")}</Label>
        <Textarea id="goal-steps" rows={3} value={values.next_steps} onChange={set("next_steps")} />
        <Hint>{t("nextStepsHint")}</Hint>
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor="goal-wait">{t("waitingFor")}</Label>
          <Input id="goal-wait" value={values.waiting_on} maxLength={500} onChange={set("waiting_on")} />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="goal-expected">{t("expectedAt")}</Label>
          <Input id="goal-expected" type="datetime-local" value={values.expected_at} onChange={set("expected_at")} />
        </div>
        <Hint className="sm:col-span-2">{t("waitingForHint")}</Hint>
      </div>
    </div>
  );
}
