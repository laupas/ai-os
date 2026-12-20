import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, BellOff, Bot, CalendarClock, Copy, CopyPlus, FolderSync, KeyRound, Pencil, Play, Plus, Trash2, UsersRound, Workflow, X, Zap } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { InstalledVersion } from "@/components/installed-version";
import { byNewest, byText, ListView } from "@/components/list-view";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { ChannelChoice } from "@/components/channel-choice";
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
import { api, type SyncCheck, type Trigger, type UserRef } from "@/lib/api";
import { describeCron } from "@/lib/cron-schedule";
import { RenameButton } from "@/components/rename-button";
import { useConfirm } from "@/lib/confirm";
import { can, useMe } from "@/lib/use-me";
import { useTeams } from "@/lib/use-teams";
import { when } from "@/lib/utils";
import { tr, useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { triggersPageMessages } from "@/i18n/messages/triggers-page";
import { RunOutcomeBadge, TriggerRunsSheet } from "@/pages/trigger-runs";


interface TriggersData {
  triggers: Trigger[];
  users: UserRef[];
  /** Agents a run can go to directly, besides the orchestrator. */
  agents: string[];
  /** Workflows a trigger can start, with their inputs' schema. */
  workflows?: { id: string; inputs: Record<string, any> }[];
  /** Storages a trigger can sync (administrators only). */
  storages?: { id: string; title: string }[];
}

// A datetime-local input holds local time without a zone; the API wants one.
/** A webhook token, shown once: right after it was made. */
interface Revealed {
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

/** A free name for a copy of `name`: `<name>-copy`, `<name>-copy-2`, ... */
const copyName = (name: string, triggers: Trigger[]) => {
  const taken = new Set(triggers.map((x) => x.name));
  const base = `${name.slice(0, 59)}-copy`;
  if (!taken.has(base)) return base;
  let n = 2;
  while (taken.has(`${base.slice(0, 63 - String(n).length)}-${n}`)) n++;
  return `${base.slice(0, 63 - String(n).length)}-${n}`;
};

const hookUrl = (name: string) => `${window.location.origin}/hooks/triggers/${encodeURIComponent(name)}`;

const toLocalInput = (iso: string | null) => {
  if (!iso) return "";
  const d = new Date(iso);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
};

export function TriggersPage() {
  const t = useT(triggersPageMessages);
  const common = useT(commonMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const { data, isLoading, error } = useQuery({
    queryKey: ["triggers"],
    queryFn: () => api<TriggersData>("GET", "/api/triggers"),
  });
  const [editing, setEditing] = useState<Trigger | "new" | null>(null);
  const [showingRuns, setShowingRuns] = useState<Trigger | null>(null);
  const [revealed, setRevealed] = useState<Revealed | null>(null);
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["triggers"] });
  const act = useMutation({
    mutationFn: async ({ s, action }: { s: Trigger; action: "toggle" | "run" | "token" | "delete" | "duplicate" }) => {
      const path = `/api/triggers/${encodeURIComponent(s.name)}`;
      if (action === "toggle") return api("PATCH", path, { enabled: !s.enabled });
      if (action === "run") return api("POST", `${path}/run`);
      // Off, and without its webhook: a copy should not fire twice before it is changed.
      if (action === "duplicate")
        return api("POST", "/api/triggers", {
          name: copyName(s.name, data?.triggers ?? []),
          prompt: s.prompt,
          workflow: s.workflow ?? null,
          inputs: s.inputs ?? {},
          cron: s.cron,
          once_at: s.once_at,
          timezone: s.timezone,
          user_id: s.user_id,
          agent: s.agent,
          team_id: s.team_id ?? null,
          channels: s.channels ?? null,
          quiet: s.quiet ?? false,
          enabled: false,
          max_lateness_minutes: s.max_lateness_minutes,
          webhook: false,
        });
      if (action === "token") return api<{ token: string }>("POST", `${path}/webhook`);
      return api("DELETE", path);
    },
    onSuccess: (result, { s, action }) => {
      if (action === "run") toast.success(t("started"));
      if (action === "duplicate") toast.success(t("copied", { name: (result as { name: string }).name }));
      if (action === "token") setRevealed({ name: s.name, token: (result as { token: string }).token });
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
        title={t("title")}
        description={t("description")}
        actions={
          <Button onClick={() => setEditing("new")}>
            <Plus /> {t("newTrigger")}
          </Button>
        }
      />
      {revealed ? <TokenCard revealed={revealed} body={exampleBody(revealed.name, data)} onClose={() => setRevealed(null)} /> : null}
      {isLoading ? <Loading /> : null}
      {error ? <ErrorBox error={error} /> : null}
      {data ? (
        <ListView
          items={data.triggers}
          noun={t("noun")}
          sorts={[
            { label: common("name"), compare: byText((s: Trigger) => s.name) },
            // Soonest first; one that will not run goes last.
            { label: t("sortNextRun"), compare: (a: Trigger, b: Trigger) => (a.next_run ?? "~").localeCompare(b.next_run ?? "~") },
            { label: t("sortLastRun"), compare: byNewest((s: Trigger) => s.last_fired_at) },
          ]}
          keyOf={(s) => s.name}
          text={(s) => `${s.name} ${s.prompt} ${s.workflow ?? ""} ${s.cron.join(" ")}`}
          facets={[
            { label: t("facetStates"), value: (s) => (s.enabled ? "on" : "off"), options: ["on", "off"], optionLabel: (v) => (v === "on" ? common("on") : common("off")) },
            { label: t("facetUsers"), value: (s) => userName(s.user_id) },
            { label: t("facetAgents"), value: (s) => s.agent ?? "orchestrator", optionLabel: (v) => (v === "orchestrator" ? t("orchestrator") : v) },
          ]}
          empty={t("empty")}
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
                  <InstalledVersion kind="trigger" id={s.name} />
                  {!s.enabled ? (
                    <Badge variant="secondary">{t("off")}</Badge>
                  ) : s.next_run ? (
                    <Badge variant="success">{t("next", { when: when(s.next_run) })}</Badge>
                  ) : null}
                  {s.webhook ? (
                    <Badge variant="outline" className="gap-1">
                      <Zap className="size-3" /> {t("webhook")}
                    </Badge>
                  ) : null}
                  {s.quiet ? (
                    <Badge variant="outline" className="gap-1" title={t("quiet")}>
                      <BellOff className="size-3" /> {t("checklist")}
                    </Badge>
                  ) : null}
                  <Badge variant="outline">{t("forUser", { name: userName(s.user_id) })}</Badge>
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
                  {s.sync ? (
                    <Badge variant="outline" className="gap-1">
                      <FolderSync className="size-3" /> {s.sync}
                    </Badge>
                  ) : null}
                  {s.last_run ? (
                    <span className="inline-flex items-center gap-1 text-xs text-muted-foreground" title={when(s.last_run.started_at)}>
                      <RunOutcomeBadge run={s.last_run} />
                      {when(s.last_run.started_at)}
                    </span>
                  ) : null}
                </div>
                <p className="mt-1 line-clamp-2 text-sm text-muted-foreground">
                  {s.sync ? t("syncsStorage", { storage: s.sync }) : s.workflow ? t("startsWorkflow", { workflow: s.workflow }) : s.prompt}
                </p>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {s.cron.length ? (
                    s.cron.map((c) => (
                      <span key={c} title={c} className="rounded bg-muted px-1.5 py-0.5 text-xs">
                        {describeCron(c)}
                      </span>
                    ))
                  ) : s.once_at ? (
                    <span className="text-xs text-muted-foreground">{t("onceAt", { when: when(s.once_at) })}</span>
                  ) : (
                    <span className="text-xs text-muted-foreground">{t("onlyWebhook")}</span>
                  )}
                </div>
              </div>
              <Switch checked={s.enabled} onCheckedChange={() => act.mutate({ s, action: "toggle" })} aria-label={common("enabled")} />
            </div>
            <div className="mt-3 flex flex-wrap gap-2 border-t pt-3">
              <Button size="sm" variant="outline" onClick={() => setEditing(s)}>
                <Pencil /> {common("edit")}
              </Button>
              <Button size="sm" variant="outline" onClick={() => act.mutate({ s, action: "run" })}>
                <Play /> {t("runNow")}
              </Button>
              <Button size="sm" variant="outline" onClick={() => setShowingRuns(s)}>
                <Activity /> {t("lastRuns")}
              </Button>
              <Button size="sm" variant="outline" onClick={() => act.mutate({ s, action: "duplicate" })}>
                <CopyPlus /> {common("duplicate")}
              </Button>
              {s.webhook ? (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={async () => {
                    if (
                      await confirm({
                        title: t("newTokenTitle", { name: s.name }),
                        body: t("newTokenBody"),
                        action: t("makeNewToken"),
                      })
                    )
                      act.mutate({ s, action: "token" });
                  }}
                >
                  <KeyRound /> {t("newToken")}
                </Button>
              ) : null}
              <span className="flex-1" />
              <Button
                size="sm"
                variant="ghost"
                className="text-destructive"
                onClick={async () => {
                  if (await confirm({ title: t("deleteTitle", { name: s.name }), action: common("delete"), destructive: true }))
                    act.mutate({ s, action: "delete" });
                }}
              >
                <Trash2 /> {common("delete")}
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
              storages={data.storages ?? []}
              onDone={(made) => {
                setEditing(null);
                if (made) setRevealed(made);
                void refresh();
              }}
            />
          ) : null}
        </SheetContent>
      </Sheet>
      <TriggerRunsSheet trigger={showingRuns} onClose={() => setShowingRuns(null)} />
    </Page>
  );
}

/** Whether the person a sync reads with is signed in to the connector that reads
 * its folder: without it, every run fails. */
function SyncSignIn({ url, userId }: { url: string | null; userId: string }) {
  const t = useT(triggersPageMessages);
  const { data } = useQuery({
    queryKey: ["sync-check", url, userId],
    queryFn: () =>
      api<SyncCheck>("GET", `/api/storages/sync-check?url=${encodeURIComponent(url ?? "")}&user_id=${encodeURIComponent(userId)}`),
    enabled: Boolean(url && userId),
  });
  const found = data?.connectors[0];
  if (!found) return null;
  return (
    <Hint className={found.signed_in ? "block" : "block text-destructive"}>
      {found.signed_in ? t("syncSignedIn", { connector: found.name }) : t("syncNotSignedIn", { connector: found.name })}
    </Hint>
  );
}

function TriggerForm({
  trigger: s,
  users,
  agents,
  workflows,
  storages,
  onDone,
}: {
  trigger: Trigger | null;
  users: UserRef[];
  agents: string[];
  workflows: { id: string; inputs: Record<string, any> }[];
  storages: { id: string; title: string; url?: string | null }[];
  onDone: (made?: Revealed) => void;
}) {
  const t = useT(triggersPageMessages);
  const common = useT(commonMessages);
  const { data: me } = useMe();
  const { data: teams = [] } = useTeams();
  const defaultUser = users.find((u) => u.name === me?.name)?.id ?? users[0]?.id ?? "";
  const [form, setForm] = useState({
    name: "",
    prompt: s?.prompt ?? "",
    does: s?.sync ? "sync" : s?.workflow ? "workflow" : "prompt",
    workflow: s?.workflow ?? workflows[0]?.id ?? "",
    sync: s?.sync ?? storages[0]?.id ?? "",
    inputs: (s?.inputs ?? {}) as Record<string, unknown>,
    timing: s?.once_at ? "once" : s && !s.cron.length ? "webhook" : "cron",
    webhook: s?.webhook ?? false,
    cron: s?.cron.length ? s.cron : ["0 7 * * 1-5"],
    once_at: toLocalInput(s?.once_at ?? null),
    timezone: s?.timezone ?? "Europe/Zurich",
    user_id: s?.user_id ?? defaultUser,
    agent: s?.agent ?? "",
    team_id: s?.team_id ?? "",
    channels: (s?.channels ?? null) as string[] | null,
    quiet: s?.quiet ?? false,
    enabled: s?.enabled ?? true,
    max_lateness_minutes: String(s?.max_lateness_minutes ?? 60),
  });
  const set = (patch: Partial<typeof form>) => setForm((f) => ({ ...f, ...patch }));
  const save = useMutation({
    mutationFn: () => {
      const once = form.timing === "once";
      const hookOnly = form.timing === "webhook";
      if (once && !form.once_at) throw new Error(t("pickWhen"));
      if (form.timing === "cron" && !form.cron.length) throw new Error(t("sayWhen"));
      const body = {
        ...(s ? {} : { name: form.name.trim() }),
        prompt: form.does === "prompt" ? form.prompt.trim() : "",
        workflow: form.does === "workflow" ? form.workflow : null,
        inputs: form.does === "workflow" ? prune(form.inputs) : {},
        sync: form.does === "sync" ? form.sync : null,
        cron: once || hookOnly ? [] : form.cron,
        once_at: once ? new Date(form.once_at).toISOString() : null,
        timezone: form.timezone.trim(),
        user_id: form.user_id,
        agent: form.does === "prompt" ? form.agent || null : null,
        team_id: form.team_id || null,
        channels: form.does === "prompt" ? form.channels : null,
        quiet: form.does === "prompt" && form.quiet,
        enabled: form.enabled,
        max_lateness_minutes: Number(form.max_lateness_minutes),
        webhook: hookOnly || form.webhook,
      };
      return s
        ? api<{ token: string | null }>("PUT", `/api/triggers/${encodeURIComponent(s.name)}`, body)
        : api<{ name: string; token: string | null }>("POST", "/api/triggers", body);
    },
    onSuccess: (result) => {
      toast.success(s ? t("savedDot") : t("createdDot"));
      const name = s?.name ?? ("name" in result ? String(result.name) : "");
      onDone(result.token ? { name, token: result.token } : undefined);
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
        <SheetTitle className="flex items-center gap-1">
          {s ? t("editTitle", { name: s.name }) : t("newTrigger")}
          {s ? <RenameButton kind="trigger" name={s.name} size="icon" onRenamed={() => onDone()} /> : null}
        </SheetTitle>
        <SheetDescription>{t("sheetDescription")}</SheetDescription>
      </SheetHeader>
      <div className="flex-1 space-y-4 overflow-y-auto p-4">
        {s ? null : (
          <Label>
            {common("name")}
            <Input required pattern="[a-z0-9][a-z0-9\-]{0,63}" value={form.name} onChange={(e) => set({ name: e.target.value })} placeholder="morning-brief" />
            <Hint>{t("nameHint")}</Hint>
          </Label>
        )}
        {workflows.length || storages.length || form.does !== "prompt" ? (
          <Tabs value={form.does} onValueChange={(does) => set({ does })}>
            <TabsList>
              <TabsTrigger value="prompt">{t("tabPrompt")}</TabsTrigger>
              {workflows.length || form.does === "workflow" ? <TabsTrigger value="workflow">{t("tabWorkflow")}</TabsTrigger> : null}
              {storages.length || form.does === "sync" ? <TabsTrigger value="sync">{t("tabSync")}</TabsTrigger> : null}
            </TabsList>
          </Tabs>
        ) : null}
        {form.does === "sync" ? (
          <Label>
            {t("syncStorage")}
            <NativeSelect value={form.sync} onChange={(e) => set({ sync: e.target.value })}>
              {[...new Set([...storages.map((x) => x.id), form.sync])].filter(Boolean).map((id) => (
                <option key={id} value={id}>
                  {storages.find((x) => x.id === id)?.title ?? id} ({id})
                </option>
              ))}
            </NativeSelect>
            <Hint>{t("syncHint")}</Hint>
            <SyncSignIn url={storages.find((x) => x.id === form.sync)?.url ?? null} userId={form.user_id} />
          </Label>
        ) : form.does === "workflow" ? (
          <>
            <Label>
              {t("tabWorkflow")}
              <NativeSelect value={form.workflow} onChange={(e) => set({ workflow: e.target.value, inputs: {} })}>
                {[...new Set([...workflows.map((w) => w.id), form.workflow])].filter(Boolean).map((w) => (
                  <option key={w} value={w}>
                    {w}
                  </option>
                ))}
              </NativeSelect>
              <Hint>{t("workflowHint")}</Hint>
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
        <div className="space-y-1">
          <label className="flex items-center gap-3 text-sm font-medium">
            <Switch checked={form.quiet} onCheckedChange={(quiet) => set({ quiet })} /> {t("quiet")}
          </label>
          <Hint>{t("quietHint")}</Hint>
        </div>
        <Label>
          {t("tabPrompt")}
          <Textarea required rows={5} value={form.prompt} onChange={(e) => set({ prompt: e.target.value })} />
          <Hint>{t("promptHint")}</Hint>
        </Label>
        <Label>
          {t("agent")}
          <NativeSelect value={form.agent} onChange={(e) => set({ agent: e.target.value })}>
            <option value="">{t("anyAgent")}</option>
            {[...new Set([...agents, ...(form.agent ? [form.agent] : [])])].map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </NativeSelect>
          <Hint>{t("agentHint")}</Hint>
        </Label>
        <div className="space-y-1.5">
          <div className="text-sm font-medium">{t("opensOn")}</div>
          {(users.find((u) => u.id === form.user_id)?.channels ?? []).length || form.channels?.length ? (
            <ChannelChoice
              value={form.channels}
              channels={users.find((u) => u.id === form.user_id)?.channels ?? []}
              labels={{ every: t("opensOnUser"), chosen: t("opensOnChosen"), none: t("opensOnNone") }}
              onChange={(channels) => set({ channels })}
            />
          ) : (
            <Hint>{t("opensOnNone")}</Hint>
          )}
          <Hint>{t("opensOnHint")}</Hint>
        </div>
          </>
        )}
        <Tabs value={form.timing} onValueChange={(timing) => set({ timing })}>
          <TabsList>
            <TabsTrigger value="cron">{t("repeat")}</TabsTrigger>
            <TabsTrigger value="once">{t("once")}</TabsTrigger>
            <TabsTrigger value="webhook">{t("webhookOnly")}</TabsTrigger>
          </TabsList>
        </Tabs>
        {form.timing === "webhook" ? (
          <Hint>{t("webhookOnlyHint")}</Hint>
        ) : form.timing === "cron" ? (
          <ScheduleBuilder cron={form.cron} timezone={form.timezone} onChange={(cron) => set({ cron })} />
        ) : (
          <Label>
            {t("at")}
            <Input type="datetime-local" value={form.once_at} onChange={(e) => set({ once_at: e.target.value })} />
          </Label>
        )}
        {form.timing !== "webhook" ? (
          <label className="flex items-center gap-3 text-sm font-medium">
            <Switch checked={form.webhook} onCheckedChange={(webhook) => set({ webhook })} /> {t("alsoWebhook")}
          </label>
        ) : null}
        <div className="grid gap-4 sm:grid-cols-2">
          <Label>
            {t("for")}
            <NativeSelect value={form.user_id} onChange={(e) => set({ user_id: e.target.value })}>
              {users.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name}
                </option>
              ))}
            </NativeSelect>
            <Hint>{t("forHint")}</Hint>
          </Label>
          {teams.length ? (
            <Label>
              {t("shareWithTeam")}
              <NativeSelect value={form.team_id} onChange={(e) => set({ team_id: e.target.value })}>
                <option value="">{t("noTeam")}</option>
                {teams
                  .filter((t) => t.id === form.team_id || (users.find((u) => u.id === form.user_id)?.team_ids ?? []).includes(t.id))
                  .map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
              </NativeSelect>
              <Hint>{t("teamHint")}</Hint>
            </Label>
          ) : null}
          <Label>
            {t("timeZone")}
            <Input list="trigger-timezones" value={form.timezone} onChange={(e) => set({ timezone: e.target.value })} />
            <datalist id="trigger-timezones">
              {TIME_ZONES.map((z) => (
                <option key={z} value={z} />
              ))}
            </datalist>
          </Label>
          <Label>
            {t("skipIfLate")}
            <Input type="number" min={1} value={form.max_lateness_minutes} onChange={(e) => set({ max_lateness_minutes: e.target.value })} />
          </Label>
          <label className="flex items-center gap-3 text-sm font-medium sm:pt-6">
            <Switch checked={form.enabled} onCheckedChange={(enabled) => set({ enabled })} /> {common("enabled")}
          </label>
        </div>
      </div>
      <div className="flex gap-2 border-t p-4 pb-[calc(env(safe-area-inset-bottom)+1rem)]">
        <Button type="submit" disabled={save.isPending} className="flex-1 sm:flex-none">
          {s ? common("save") : common("create")}
        </Button>
        <Button type="button" variant="outline" onClick={() => onDone()}>
          {common("cancel")}
        </Button>
        {/* A trigger's history is everyone's triggers' history: for administrators. */}
        {s && can(me, "administer") ? <HistoryButton kind="triggers" id={s.name} label={s.name} onRestored={onDone} /> : null}
      </div>
    </form>
  );
}

/** What a call may send: for a trigger that starts a workflow, each of its inputs
 * (those the trigger sets marked as overriding its value), else some text. */
function exampleBody(name: string, data: TriggersData | undefined): string {
  const trigger = data?.triggers.find((t) => t.name === name);
  const workflow = trigger?.workflow ? data?.workflows?.find((w) => w.id === trigger.workflow) : undefined;
  if (!trigger?.workflow) return JSON.stringify({ text: tr(triggersPageMessages)("exampleText") });
  const names = Object.keys(workflow?.inputs?.properties ?? {});
  const set = trigger.inputs ?? {};
  const body = Object.fromEntries(
    [...new Set([...names, ...Object.keys(set)])].map((name) => [name, name in set ? "<overwrite_default_if_wished>" : "<value>"]),
  );
  return JSON.stringify(body, null, 2).replace(/\n/g, "\n    ");
}

function TokenCard({ revealed, body, onClose }: { revealed: Revealed; body: string; onClose: () => void }) {
  const url = hookUrl(revealed.name);
  const curl = `curl -X POST ${url} \\\n  -H "Authorization: Bearer ${revealed.token}" \\\n  -H "Content-Type: application/json" \\\n  -d '${body}'`;
  const t = useT(triggersPageMessages);
  const common = useT(commonMessages);
  const copy = (text: string) => navigator.clipboard.writeText(text).then(() => toast.success(t("copiedDot")));
  return (
    <Card className="mb-4 space-y-3 border-amber-500/50 p-4">
      <div className="flex items-start gap-3">
        <Zap className="mt-0.5 size-4 shrink-0" />
        <div className="min-w-0 flex-1">
          <div className="font-medium">{t("webhookFor", { name: revealed.name })}</div>
          <p className="text-sm text-muted-foreground">{t("tokenOnce")}</p>
        </div>
        <Button size="icon" variant="ghost" onClick={onClose} aria-label={common("close")}>
          <X />
        </Button>
      </div>
      {[
        ["URL (POST)", url],
        [t("token"), revealed.token],
      ].map(([label, value]) => (
        <div key={label} className="space-y-1">
          <div className="text-xs font-medium text-muted-foreground">{label}</div>
          <div className="flex items-center gap-2">
            <code className="min-w-0 flex-1 truncate rounded bg-muted px-2 py-1 text-xs">{value}</code>
            <Button size="icon" variant="outline" onClick={() => copy(value)} aria-label={t("copyLabel", { label })}>
              <Copy />
            </Button>
          </div>
        </div>
      ))}
      <pre className="overflow-x-auto rounded bg-muted p-2 text-xs">{curl}</pre>
    </Card>
  );
}
