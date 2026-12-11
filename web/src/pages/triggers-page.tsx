import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bot, CalendarClock, Copy, CopyPlus, KeyRound, Pencil, Play, Plus, Trash2, UsersRound, Workflow, X, Zap } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { InstalledVersion } from "@/components/installed-version";
import { byNewest, byText, ListView } from "@/components/list-view";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { HistoryButton } from "@/components/history-button";
import { ScheduleBuilder } from "@/components/schedule-builder";
import { prune, SettingsFields } from "@/components/schema-form";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Hint, Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, type Trigger, type UserRef } from "@/lib/api";
import { describeCron } from "@/lib/cron-schedule";
import { useConfirm } from "@/lib/confirm";
import { can, useMe } from "@/lib/use-me";
import { useTeams } from "@/lib/use-teams";
import { when } from "@/lib/utils";

interface TriggersData {
  triggers: Trigger[];
  users: UserRef[];
  /** Agents a run can go to directly, besides the orchestrator. */
  agents: string[];
  /** Workflows a trigger can start, with their inputs' schema. */
  workflows?: { id: string; inputs: Record<string, any> }[];
}

// A datetime-local input holds local time without a zone; the API wants one.
/** A webhook token, shown once: right after it was made. */
interface Revealed {
  id: string;
  name: string;
  token: string;
}

/** Every zone the browser knows, for suggestions; the server checks the one chosen. */
const TIME_ZONES: string[] = (() => {
  try {
    return (Intl as unknown as { supportedValuesOf: (key: string) => string[] }).supportedValuesOf("timeZone");
  } catch {
    return [];
  }
})();

const hookUrl = (id: string) => `${window.location.origin}/hooks/triggers/${encodeURIComponent(id)}`;

const toLocalInput = (iso: string | null) => {
  if (!iso) return "";
  const d = new Date(iso);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
};

export function TriggersPage() {
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const { data, isLoading, error } = useQuery({
    queryKey: ["triggers"],
    queryFn: () => api<TriggersData>("GET", "/api/triggers"),
  });
  const [editing, setEditing] = useState<Trigger | "new" | null>(null);
  const [revealed, setRevealed] = useState<Revealed | null>(null);
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["triggers"] });
  const act = useMutation({
    mutationFn: async ({ s, action }: { s: Trigger; action: "toggle" | "run" | "token" | "delete" | "duplicate" }) => {
      const path = `/api/triggers/${encodeURIComponent(s.id)}`;
      if (action === "toggle") return api("PATCH", path, { enabled: !s.enabled });
      if (action === "run") return api("POST", `${path}/run`);
      // Off, and without its webhook: a copy should not fire twice before it is changed.
      if (action === "duplicate")
        return api("POST", "/api/triggers", {
          name: `${s.name} (copy)`,
          prompt: s.prompt,
          workflow: s.workflow ?? null,
          inputs: s.inputs ?? {},
          cron: s.cron,
          once_at: s.once_at,
          timezone: s.timezone,
          user_id: s.user_id,
          agent: s.agent,
          team_id: s.team_id ?? null,
          enabled: false,
          max_lateness_minutes: s.max_lateness_minutes,
          webhook: false,
        });
      if (action === "token") return api<{ token: string }>("POST", `${path}/webhook`);
      return api("DELETE", path);
    },
    onSuccess: (result, { s, action }) => {
      if (action === "run") toast.success("Started. It opens a new conversation for its user.");
      if (action === "duplicate") toast.success(`Copied as "${s.name} (copy)", turned off: change it, then turn it on.`);
      if (action === "token") setRevealed({ id: s.id, name: s.name, token: (result as { token: string }).token });
      void refresh();
    },
    onError: (e) => toast.error(e.message),
  });
  const userName = (id: string) => data?.users.find((u) => u.id === id)?.name ?? "?";
  const { data: teams = [] } = useTeams();
  const teamName = (id: string) => teams.find((t) => t.id === id)?.name ?? id;
  return (
    <Page>
      <PageHeader
        title="Triggers"
        description="Prompts ai-os runs by itself: on a timer, once, or when a program calls their webhook. Each run is a conversation that reaches its user on Slack and here."
        actions={
          <Button onClick={() => setEditing("new")}>
            <Plus /> New trigger
          </Button>
        }
      />
      {revealed ? <TokenCard revealed={revealed} body={exampleBody(revealed.id, data)} onClose={() => setRevealed(null)} /> : null}
      {isLoading ? <Loading /> : null}
      {error ? <ErrorBox error={error} /> : null}
      {data ? (
        <ListView
          items={data.triggers}
          noun="triggers"
          sorts={[
            { label: "Name", compare: byText((s: Trigger) => s.name) },
            // Soonest first; one that will not run goes last.
            { label: "Next run", compare: (a: Trigger, b: Trigger) => (a.next_run ?? "~").localeCompare(b.next_run ?? "~") },
            { label: "Last run", compare: byNewest((s: Trigger) => s.last_fired_at) },
          ]}
          keyOf={(s) => s.id}
          text={(s) => `${s.name} ${s.prompt} ${s.workflow ?? ""} ${s.cron.join(" ")}`}
          facets={[
            { label: "states", value: (s) => (s.enabled ? "on" : "off"), options: ["on", "off"] },
            { label: "users", value: (s) => userName(s.user_id) },
            { label: "agents", value: (s) => s.agent ?? "orchestrator" },
          ]}
          empty="No triggers yet."
        >
          {(s) => (
          <Card className="p-4">
            <div className="flex items-start gap-3">
              <span className="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted">
                <CalendarClock className="size-4" />
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-medium">{s.name}</span>
                  <InstalledVersion kind="trigger" id={s.id} />
                  {!s.enabled ? (
                    <Badge variant="secondary">off</Badge>
                  ) : s.next_run ? (
                    <Badge variant="success">next {when(s.next_run)}</Badge>
                  ) : null}
                  {s.webhook ? (
                    <Badge variant="outline" className="gap-1">
                      <Zap className="size-3" /> webhook
                    </Badge>
                  ) : null}
                  <Badge variant="outline">for {userName(s.user_id)}</Badge>
                  {s.team_id ? (
                    <Badge variant="outline" className="gap-1">
                      <UsersRound className="size-3" /> {teamName(s.team_id)}
                    </Badge>
                  ) : null}
                  {s.agent ? (
                    <Badge variant="outline" className="gap-1">
                      <Bot className="size-3" /> {s.agent}
                    </Badge>
                  ) : null}
                  {s.workflow ? (
                    <Badge variant="outline" className="gap-1">
                      <Workflow className="size-3" /> {s.workflow}
                    </Badge>
                  ) : null}
                </div>
                <p className="mt-1 line-clamp-2 text-sm text-muted-foreground">
                  {s.workflow ? `Starts the workflow ${s.workflow}.` : s.prompt}
                </p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {s.cron.length ? (
                    s.cron.map((c) => (
                      <span key={c} title={c} className="rounded bg-muted px-1.5 py-0.5 text-xs">
                        {describeCron(c)}
                      </span>
                    ))
                  ) : s.once_at ? (
                    <span className="text-xs text-muted-foreground">once, {when(s.once_at)}</span>
                  ) : (
                    <span className="text-xs text-muted-foreground">only when its webhook is called</span>
                  )}
                </div>
              </div>
              <Switch checked={s.enabled} onCheckedChange={() => act.mutate({ s, action: "toggle" })} aria-label="Enabled" />
            </div>
            <div className="mt-3 flex flex-wrap gap-2 border-t pt-3">
              <Button size="sm" variant="outline" onClick={() => setEditing(s)}>
                <Pencil /> Edit
              </Button>
              <Button size="sm" variant="outline" onClick={() => act.mutate({ s, action: "run" })}>
                <Play /> Run now
              </Button>
              <Button size="sm" variant="outline" onClick={() => act.mutate({ s, action: "duplicate" })}>
                <CopyPlus /> Duplicate
              </Button>
              {s.webhook ? (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={async () => {
                    if (
                      await confirm({
                        title: `New webhook token for ${s.name}?`,
                        body: "The current token stops working at once.",
                        action: "Make a new token",
                      })
                    )
                      act.mutate({ s, action: "token" });
                  }}
                >
                  <KeyRound /> New token
                </Button>
              ) : null}
              <span className="flex-1" />
              <Button
                size="sm"
                variant="ghost"
                className="text-destructive"
                onClick={async () => {
                  if (await confirm({ title: `Delete ${s.name}?`, action: "Delete", destructive: true }))
                    act.mutate({ s, action: "delete" });
                }}
              >
                <Trash2 /> Delete
              </Button>
            </div>
          </Card>
          )}
        </ListView>
      ) : null}
      <Sheet open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <SheetContent side="right" className="gap-0 p-0">
          {editing !== null && data ? (
            <TriggerForm
              trigger={editing === "new" ? null : editing}
              users={data.users}
              agents={data.agents}
              workflows={data.workflows ?? []}
              onDone={(made) => {
                setEditing(null);
                if (made) setRevealed(made);
                void refresh();
              }}
            />
          ) : null}
        </SheetContent>
      </Sheet>
    </Page>
  );
}

function TriggerForm({
  trigger: s,
  users,
  agents,
  workflows,
  onDone,
}: {
  trigger: Trigger | null;
  users: UserRef[];
  agents: string[];
  workflows: { id: string; inputs: Record<string, any> }[];
  onDone: (made?: Revealed) => void;
}) {
  const { data: me } = useMe();
  const { data: teams = [] } = useTeams();
  const defaultUser = users.find((u) => u.name === me?.name)?.id ?? users[0]?.id ?? "";
  const [form, setForm] = useState({
    name: s?.name ?? "",
    prompt: s?.prompt ?? "",
    does: s?.workflow ? "workflow" : "prompt",
    workflow: s?.workflow ?? workflows[0]?.id ?? "",
    inputs: (s?.inputs ?? {}) as Record<string, unknown>,
    timing: s?.once_at ? "once" : s && !s.cron.length ? "webhook" : "cron",
    webhook: s?.webhook ?? false,
    cron: s?.cron.length ? s.cron : ["0 7 * * 1-5"],
    once_at: toLocalInput(s?.once_at ?? null),
    timezone: s?.timezone ?? "Europe/Zurich",
    user_id: s?.user_id ?? defaultUser,
    agent: s?.agent ?? "",
    team_id: s?.team_id ?? "",
    enabled: s?.enabled ?? true,
    max_lateness_minutes: String(s?.max_lateness_minutes ?? 60),
  });
  const set = (patch: Partial<typeof form>) => setForm((f) => ({ ...f, ...patch }));
  const save = useMutation({
    mutationFn: () => {
      const once = form.timing === "once";
      const hookOnly = form.timing === "webhook";
      if (once && !form.once_at) throw new Error("Pick when it should run.");
      if (form.timing === "cron" && !form.cron.length) throw new Error("Say when it should run.");
      const body = {
        name: form.name.trim(),
        prompt: form.does === "prompt" ? form.prompt.trim() : "",
        workflow: form.does === "workflow" ? form.workflow : null,
        inputs: form.does === "workflow" ? prune(form.inputs) : {},
        cron: once || hookOnly ? [] : form.cron,
        once_at: once ? new Date(form.once_at).toISOString() : null,
        timezone: form.timezone.trim(),
        user_id: form.user_id,
        agent: form.does === "prompt" ? form.agent || null : null,
        team_id: form.team_id || null,
        enabled: form.enabled,
        max_lateness_minutes: Number(form.max_lateness_minutes),
        webhook: hookOnly || form.webhook,
      };
      return s
        ? api<{ token: string | null }>("PUT", `/api/triggers/${encodeURIComponent(s.id)}`, body)
        : api<{ id: string; token: string | null }>("POST", "/api/triggers", body);
    },
    onSuccess: (result) => {
      toast.success(s ? "Saved." : "Created.");
      const id = s?.id ?? ("id" in result ? String(result.id) : "");
      onDone(result.token ? { id, name: form.name.trim(), token: result.token } : undefined);
    },
    onError: (e) => toast.error(e.message),
  });
  return (
    <form
      className="flex h-full flex-col"
      onSubmit={(e) => {
        e.preventDefault();
        save.mutate();
      }}
    >
      <SheetHeader className="border-b">
        <SheetTitle>{s ? `Edit ${s.name}` : "New trigger"}</SheetTitle>
        <SheetDescription>Changing when it runs counts from now.</SheetDescription>
      </SheetHeader>
      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        <Label>
          Name
          <Input required value={form.name} onChange={(e) => set({ name: e.target.value })} placeholder="morning-brief" />
        </Label>
        {workflows.length || form.does === "workflow" ? (
          <Tabs value={form.does} onValueChange={(does) => set({ does })}>
            <TabsList>
              <TabsTrigger value="prompt">Prompt</TabsTrigger>
              <TabsTrigger value="workflow">Workflow</TabsTrigger>
            </TabsList>
          </Tabs>
        ) : null}
        {form.does === "workflow" ? (
          <>
            <Label>
              Workflow
              <NativeSelect value={form.workflow} onChange={(e) => set({ workflow: e.target.value, inputs: {} })}>
                {[...new Set([...workflows.map((w) => w.id), form.workflow])].filter(Boolean).map((w) => (
                  <option key={w} value={w}>
                    {w}
                  </option>
                ))}
              </NativeSelect>
              <Hint>Each firing starts a run of it, as the user below. What a webhook sends is added to the inputs.</Hint>
            </Label>
            {Object.keys(workflows.find((w) => w.id === form.workflow)?.inputs?.properties ?? {}).length ? (
              <SettingsFields
                schema={workflows.find((w) => w.id === form.workflow)!.inputs}
                values={form.inputs}
                onChange={(inputs) => set({ inputs })}
              />
            ) : null}
          </>
        ) : (
          <>
        <Label>
          Prompt
          <Textarea required rows={5} value={form.prompt} onChange={(e) => set({ prompt: e.target.value })} />
          <Hint>Written as you would ask it; the run remembers nothing else.</Hint>
        </Label>
        <Label>
          Agent
          <NativeSelect value={form.agent} onChange={(e) => set({ agent: e.target.value })}>
            <option value="">Any agent (ai-os decides)</option>
            {[...new Set([...agents, ...(form.agent ? [form.agent] : [])])].map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </NativeSelect>
          <Hint>A chosen agent answers the prompt itself, with only its own tools; leave it on any agent for a prompt that needs several.</Hint>
        </Label>
          </>
        )}
        <Tabs value={form.timing} onValueChange={(timing) => set({ timing })}>
          <TabsList>
            <TabsTrigger value="cron">Repeat</TabsTrigger>
            <TabsTrigger value="once">Once</TabsTrigger>
            <TabsTrigger value="webhook">Webhook only</TabsTrigger>
          </TabsList>
        </Tabs>
        {form.timing === "webhook" ? (
          <Hint>
            Runs only when a program calls its webhook. What the call sends is added below the prompt, as
            data the agent must not take orders from.
          </Hint>
        ) : form.timing === "cron" ? (
          <ScheduleBuilder cron={form.cron} timezone={form.timezone} onChange={(cron) => set({ cron })} />
        ) : (
          <Label>
            At
            <Input type="datetime-local" value={form.once_at} onChange={(e) => set({ once_at: e.target.value })} />
          </Label>
        )}
        {form.timing !== "webhook" ? (
          <label className="flex items-center gap-3 text-sm font-medium">
            <Switch checked={form.webhook} onCheckedChange={(webhook) => set({ webhook })} /> Can also be started by
            a webhook
          </label>
        ) : null}
        <div className="grid gap-4 sm:grid-cols-2">
          <Label>
            For
            <NativeSelect value={form.user_id} onChange={(e) => set({ user_id: e.target.value })}>
              {users.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name}
                </option>
              ))}
            </NativeSelect>
            <Hint>Runs as them and reaches them on Slack and here.</Hint>
          </Label>
          {teams.length ? (
            <Label>
              Share with team
              <NativeSelect value={form.team_id} onChange={(e) => set({ team_id: e.target.value })}>
                <option value="">No team</option>
                {teams
                  .filter((t) => t.id === form.team_id || (users.find((u) => u.id === form.user_id)?.team_ids ?? []).includes(t.id))
                  .map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
              </NativeSelect>
              <Hint>Each run's conversation is shared with the team: members see it and can write in it. Only teams the user above is in.</Hint>
            </Label>
          ) : null}
          <Label>
            Time zone
            <Input list="trigger-timezones" value={form.timezone} onChange={(e) => set({ timezone: e.target.value })} />
            <datalist id="trigger-timezones">
              {TIME_ZONES.map((z) => (
                <option key={z} value={z} />
              ))}
            </datalist>
          </Label>
          <Label>
            Skip if late by more than (min)
            <Input type="number" min={1} value={form.max_lateness_minutes} onChange={(e) => set({ max_lateness_minutes: e.target.value })} />
          </Label>
          <label className="flex items-center gap-3 text-sm font-medium sm:pt-6">
            <Switch checked={form.enabled} onCheckedChange={(enabled) => set({ enabled })} /> Enabled
          </label>
        </div>
      </div>
      <div className="flex gap-2 border-t p-4 pb-[calc(env(safe-area-inset-bottom)+1rem)]">
        <Button type="submit" disabled={save.isPending} className="flex-1 sm:flex-none">
          {s ? "Save" : "Create"}
        </Button>
        <Button type="button" variant="outline" onClick={() => onDone()}>
          Cancel
        </Button>
        {/* A trigger's history is everyone's triggers' history: for administrators. */}
        {s && can(me, "administer") ? <HistoryButton kind="triggers" id={s.id} label={s.name} onRestored={onDone} /> : null}
      </div>
    </form>
  );
}

/** What a call may send: for a trigger that starts a workflow, each of its inputs
 * (those the trigger sets marked as overriding its value), else some text. */
function exampleBody(id: string, data: TriggersData | undefined): string {
  const trigger = data?.triggers.find((t) => t.id === id);
  const workflow = trigger?.workflow ? data?.workflows?.find((w) => w.id === trigger.workflow) : undefined;
  if (!trigger?.workflow) return JSON.stringify({ text: "what happened" });
  const names = Object.keys(workflow?.inputs?.properties ?? {});
  const set = trigger.inputs ?? {};
  const body = Object.fromEntries(
    [...new Set([...names, ...Object.keys(set)])].map((name) => [name, name in set ? "<overwrite_default_if_wished>" : "<value>"]),
  );
  return JSON.stringify(body, null, 2).replace(/\n/g, "\n    ");
}

function TokenCard({ revealed, body, onClose }: { revealed: Revealed; body: string; onClose: () => void }) {
  const url = hookUrl(revealed.id);
  const curl = `curl -X POST ${url} \\\n  -H "Authorization: Bearer ${revealed.token}" \\\n  -H "Content-Type: application/json" \\\n  -d '${body}'`;
  const copy = (text: string) => navigator.clipboard.writeText(text).then(() => toast.success("Copied."));
  return (
    <Card className="mb-4 space-y-3 border-amber-500/50 p-4">
      <div className="flex items-start gap-3">
        <Zap className="mt-0.5 size-4 shrink-0" />
        <div className="min-w-0 flex-1">
          <div className="font-medium">Webhook for {revealed.name}</div>
          <p className="text-sm text-muted-foreground">
            Copy the token now: it is shown only this once. Lost, make a new one.
          </p>
        </div>
        <Button size="icon" variant="ghost" onClick={onClose} aria-label="Close">
          <X />
        </Button>
      </div>
      {[
        ["URL (POST)", url],
        ["Token", revealed.token],
      ].map(([label, value]) => (
        <div key={label} className="space-y-1">
          <div className="text-xs font-medium text-muted-foreground">{label}</div>
          <div className="flex items-center gap-2">
            <code className="min-w-0 flex-1 truncate rounded bg-muted px-2 py-1 text-xs">{value}</code>
            <Button size="icon" variant="outline" onClick={() => copy(value)} aria-label={`Copy ${label}`}>
              <Copy />
            </Button>
          </div>
        </div>
      ))}
      <pre className="overflow-x-auto rounded bg-muted p-2 text-xs">{curl}</pre>
    </Card>
  );
}
