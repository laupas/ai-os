import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Bot, ChevronRight, Plus } from "lucide-react";
import { RenameButton } from "@/components/rename-button";
import { Fragment, useState, type ReactNode } from "react";
import { toast } from "sonner";
import { byText, ListView } from "@/components/list-view";
import { AUDIENCE_KINDS, AudienceBadge, audienceKind } from "@/components/audience-badge";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { HistoryButton } from "@/components/history-button";
import { DuplicateButton } from "@/components/duplicate-button";
import { InstalledVersion } from "@/components/installed-version";
import { StoreUpdateButton } from "@/components/store-update-button";
import { SaveBar } from "@/components/save-bar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { CheckRow } from "@/components/ui/checkbox";
import { HelpTip } from "@/components/ui/help-tip";
import { Hint, Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import { AGENT_HELP } from "@/pages/agent-help";
import { Switch } from "@/components/ui/switch";
import { AudiencePicker } from "@/components/audience-picker";
import { AiosToolGroups } from "@/pages/aios-tool-groups";
import { api, DATA_ACCESS, type Agent, type AgentsData, type DataAccess, type DataReachRow, type HostAccess, type RunnersData, type ToolApproval } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { goSaved, href } from "@/lib/router";
import { can, useMe } from "@/lib/use-me";
import { cn } from "@/lib/utils";

// Which agent may use which built-in tool, skill and connector. ai-os enforces it in
// code on every tool call; a change applies to the next turn, no restart.

const MODELS = ["", "sonnet", "opus", "haiku"];
const HOST_ACCESS: { value: HostAccess; label: string }[] = [
  { value: "sandbox", label: "sandbox: only its own folder, Bash sandboxed" },
  { value: "files", label: "files: also the runner's shared folders" },
  { value: "shell", label: "shell: Bash on the computer" },
  { value: "full", label: "full: everything the runner's user may do" },
];
const RANK: HostAccess[] = ["sandbox", "files", "shell", "full"];
const labelsOf = (text: string) => [...new Set(text.split(/[\s,]+/).map((t) => t.trim()).filter(Boolean))];

export const useAgents = (options?: { enabled?: boolean }) =>
  useQuery({ queryKey: ["agents"], queryFn: () => api<AgentsData>("GET", "/api/agents"), ...options });

function AgentBadges({ a }: { a: Agent }) {
  return (
    <>
      {a.fixed ? <Badge variant="secondary">fixed</Badge> : null}
      {!a.enabled ? <Badge variant="destructive">off</Badge> : null}
      {a.runs_on?.length ? <Badge variant="outline" title={`Runs on a runner with: ${a.runs_on.join(", ")}`}>runner · {a.runs_on.join(", ")}</Badge> : null}
      {a.name ? <InstalledVersion kind="agent" id={a.name} /> : null}
    </>
  );
}

export function AgentsPage({ name }: { name?: string }) {
  const { data, isLoading, error } = useAgents();
  // Raised after a Store update, so the form starts again from what is saved.
  const [loaded, setLoaded] = useState(0);
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  if (name) return <AgentForm key={`${name} ${loaded}`} data={data} name={name} onReload={() => setLoaded((n) => n + 1)} />;
  const configured = new Set(data.connectors.map((c) => c.name));
  return (
    <Page>
      <PageHeader
        title={
          <span className="inline-flex items-center gap-2">
            Agents <HelpTip label="About agents">{AGENT_HELP.page}</HelpTip>
          </span>
        }
        description="The orchestrator answers every turn and delegates to the enabled agents. Each agent may use only what is granted here."
        actions={
          <Button asChild>
            <a href={href("agents", "new")}>
              <Plus /> New agent
            </a>
          </Button>
        }
      />
      <ListView
        items={data.agents}
        noun="agents"
        keyOf={(a) => a.name}
        text={(a) => `${a.name} ${a.description}`}
        facets={[
          { label: "states", value: (a) => (a.enabled ? "on" : "off"), options: ["on", "off"] },
          { label: "models", value: (a) => a.model || "default" },
          { label: "skills", value: (a) => a.skills },
          { label: "connectors", value: (a) => Object.keys(a.connectors) },
          // The orchestrator answers everyone, whatever its list says.
          { label: "audiences", value: (a) => (a.name === data.orchestrator ? "everyone" : audienceKind(a.available_to)), options: AUDIENCE_KINDS },
        ]}
        sorts={[{ label: "Name", compare: byText((a: Agent) => a.name) }]}
        className="md:grid-cols-2"
      >
        {(a) => (
          <a href={href("agents", a.name)} className="group">
            <Card className="h-full p-4 transition-colors group-hover:bg-accent/40">
              <div className="flex items-start gap-3">
                <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-muted">
                  <Bot className="size-4" />
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-medium">{a.name}</span>
                    <AgentBadges a={a} />
                    <AudienceBadge value={a.name === data.orchestrator ? ["everyone"] : a.available_to} groups={data.groups} />
                  </div>
                  <p className="mt-1 line-clamp-2 text-sm text-muted-foreground">{a.description}</p>
                  <div className="mt-2 flex flex-wrap gap-1.5 text-xs text-muted-foreground">
                    <Badge variant="outline">{a.model || "default model"}</Badge>
                    {a.builtin_tools.length ? <Badge variant="outline">{a.builtin_tools.length} tools</Badge> : null}
                    {a.skills.map((s) => (
                      <Badge key={s} variant="secondary">
                        {s}
                      </Badge>
                    ))}
                    {Object.entries(a.connectors).map(([c, t]) => (
                      <Badge key={c} variant={configured.has(c) ? "outline" : "destructive"} title={configured.has(c) ? "" : "not configured"}>
                        {c} · {t === null ? "all" : t.length}
                      </Badge>
                    ))}
                  </div>
                </div>
                <ChevronRight className="size-4 text-muted-foreground" />
              </div>
            </Card>
          </a>
        )}
      </ListView>
    </Page>
  );
}

type Grant = { on: boolean; all: boolean; tools: string[]; text: string };

function AgentForm({ data, name, onReload }: { data: AgentsData; name: string; onReload: () => void }) {
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const isNew = name === "new";
  const a: Agent | undefined = isNew
    ? { name: "", description: "", prompt: "", model: null, enabled: true, builtin_tools: [], skills: [], connectors: {}, permissions: {}, runs_on: [], host_access: "sandbox", fixed: false }
    : data.agents.find((x) => x.name === name);
  const isOrchestrator = a?.name === data.orchestrator;
  // Without administer, a fixed agent is read only, and grants that are not the caller's to give are kept as they are.
  const { data: me } = useMe();
  const admin = can(me, "administer");
  const readOnly = Boolean(a?.fixed) && !admin;
  // Delegating is the orchestrator's job; Skill is granted by naming skills below.
  const builtins = data.builtin_tools.filter((t) => t !== "Skill" && (isOrchestrator || (t !== "Task" && t !== "Agent")));
  // A grant on a connector that is not configured stays visible, or saving would drop it.
  const known = new Set(data.connectors.map((c) => c.name));
  const connectorList = [
    ...data.connectors.map((c) => ({ ...c, missing: false })),
    ...Object.keys(a?.connectors ?? {})
      .filter((c) => !known.has(c))
      .map((c) => ({ name: c, enabled: false, tools: null as string[] | null, missing: true, settings: undefined, locked: undefined })),
  ];
  const fresh = () => ({
    name: "",
    description: a?.description ?? "",
    prompt: a?.prompt ?? "",
    model: a?.model ?? "",
    enabled: a?.enabled ?? true,
    available: (a?.available_to ?? null) as string[] | null,
    runsOn: (a?.runs_on ?? []).join(", "),
    hostAccess: (a?.host_access ?? "sandbox") as HostAccess,
    builtin: new Set(a?.builtin_tools ?? []),
    skills: new Set(a?.skills ?? []),
    approvals: Object.fromEntries(Object.entries(a?.permissions ?? {}).filter(([k]) => !k.startsWith("data:"))) as Record<string, ToolApproval>,
    data: Object.fromEntries(Object.entries(a?.permissions ?? {}).filter(([k]) => k.startsWith("data:"))) as Record<string, DataAccess>,
    grants: Object.fromEntries(
      connectorList.map((c) => {
        const granted = a?.connectors[c.name];
        return [c.name, { on: c.name in (a?.connectors ?? {}), all: granted === null, tools: granted ?? [], text: (granted ?? []).join(", ") }];
      }),
    ) as Record<string, Grant>,
  });
  const [form, setForm] = useState(fresh);
  // The runners an agent with these labels could run on, and so the most access it can get.
  const runners = useQuery({
    queryKey: ["runners"],
    queryFn: () => api<RunnersData>("GET", "/api/runners"),
    enabled: admin,
  }).data?.runners;
  const wantedLabels = labelsOf(form.runsOn);
  const fitting = (runners ?? []).filter((r) => r.enabled && wantedLabels.every((l) => r.labels.includes(l) || l === `runner:${r.name}`));
  const ceiling = fitting.reduce((top, r) => Math.max(top, RANK.indexOf(r.max_host_access)), -1);
  // Without a fitting runner there is nothing to measure against: every level, with a warning.
  const levels = HOST_ACCESS.filter((h) => ceiling < 0 || RANK.indexOf(h.value) <= ceiling || h.value === form.hostAccess);
  // Bash only for an agent on a runner: in ai-os itself the environment holds the secrets.
  const offeredFor = (f: ReturnType<typeof fresh>) => [...builtins, ...(labelsOf(f.runsOn).length ? (data.host_tools ?? []) : [])];
  const offered = offeredFor(form);
  const toggle = (set: Set<string>, v: string, on: boolean) => {
    const next = new Set(set);
    if (on) next.add(v);
    else next.delete(v);
    return next;
  };
  const setGrant = (c: string, patch: Partial<Grant>) =>
    setForm((f) => ({ ...f, grants: { ...f.grants, [c]: { ...f.grants[c], ...patch } } }));
  const setApproval = (tool: string, value: ToolApproval | "") =>
    setForm((f) => {
      const approvals = { ...f.approvals };
      if (value) approvals[tool] = value;
      else delete approvals[tool];
      return { ...f, approvals };
    });
  // What a tool gets without a setting of its own, the way ToolApprovals decides it:
  // aios.yaml, then a code connector's manifest; otherwise it runs without asking.
  // An agent sets a connector granted with every tool as a whole, and one granted
  // tool by tool per tool, never both.
  const global = data.approval_tools ?? {};
  const fallback = (tool: string): Fallback => {
    const server = tool.startsWith("mcp__") ? tool.slice(5).split("__")[0] : null;
    const all = server ? `mcp__${server}__*` : null;
    const configured = global[tool] ?? (all && tool !== all ? global[all] : undefined);
    if (configured) return configured;
    const asked = server ? (data.connectors.find((c) => c.name === server)?.asked ?? []) : [];
    if (tool === all) return asked.length || Object.keys(global).some((t) => t.startsWith(`mcp__${server}__`)) ? "mixed" : "allow";
    return asked.includes(tool.slice(7 + (server?.length ?? 0))) ? "ask" : "allow";
  };
  const pick = (tool: string) => <ApprovalPick tool={tool} value={form.approvals[tool]} fallback={fallback(tool)} admin={admin} onChange={(v) => setApproval(tool, v)} />;
  const setData = (key: string, value: DataAccess | "") =>
    setForm((f) => {
      const data = { ...f.data };
      if (value) data[key] = value;
      else delete data[key];
      return { ...f, data };
    });

  // What a save writes to the file: only that decides whether anything changed.
  const toBody = (f: ReturnType<typeof fresh>, agent: Agent) => {
    const connectors: Record<string, string[] | null> = {};
    for (const c of connectorList) {
      const g = f.grants[c.name];
      if (!g.on) continue;
      const pick = c.tools && c.tools.length ? g.tools : g.text.split(",").map((t) => t.trim()).filter(Boolean);
      connectors[c.name] = g.all ? null : pick;
    }
    // Only settings for what is granted; a tool not offered here keeps its setting.
    const tools = offeredFor(f);
    const granted = (tool: string) => {
      if (!tool.startsWith("mcp__")) return f.builtin.has(tool) || !tools.includes(tool);
      const [server, name] = tool.slice(5).split("__");
      const g = f.grants[server];
      if (!g) return true;
      if (!g.on) return false;
      if (name === "*") return g.all;
      return !g.all && (g.tools.includes(name) || g.text.split(",").map((t) => t.trim()).includes(name));
    };
    const approvals = Object.fromEntries(Object.entries(f.approvals).filter(([t]) => granted(t)));
    const permissions = { ...approvals, ...f.data };
    return {
      description: f.description.trim(),
      prompt: f.prompt,
      model: f.model || null,
      enabled: agent.fixed || f.enabled,
      // Task is not offered outside the orchestrator, so keep whatever was there.
      builtin_tools: [...f.builtin].filter((t) => tools.includes(t)).concat(agent.builtin_tools.filter((t) => !tools.includes(t) && !(data.host_tools ?? []).includes(t))),
      skills: [...f.skills],
      connectors,
      permissions,
      available_to: f.available && f.available.length ? f.available : null,
      runs_on: labelsOf(f.runsOn),
      host_access: f.hostAccess,
    };
  };
  // Lists of names and the keys of a mapping, in any order, are the same.
  const snapshot = (f: ReturnType<typeof fresh>) =>
    a
      ? JSON.stringify({ name: f.name, ...toBody(f, a) }, (_key, v) =>
          Array.isArray(v) && v.every((x) => typeof x === "string")
            ? [...v].sort()
            : v && typeof v === "object" && !Array.isArray(v)
              ? Object.fromEntries(Object.entries(v).sort(([x], [y]) => x.localeCompare(y)))
              : v,
        )
      : "";
  const dirty = !readOnly && snapshot(form) !== snapshot(fresh());

  const save = useMutation({
    mutationFn: async () => {
      if (!a) throw new Error("no such agent");
      const body = toBody(form, a);
      if (isNew) return api("POST", "/api/agents", { ...body, name: form.name.trim() });
      return api("PUT", `/api/agents/${encodeURIComponent(a.name)}`, body);
    },
    onSuccess: () => {
      toast.success("Saved. Applies to the next turn.");
      void queryClient.invalidateQueries({ queryKey: ["agents"] });
      if (isNew) goSaved("agents", form.name.trim());
    },
    onError: (e) => toast.error(e.message),
  });

  if (!a) return <ErrorBox error={new Error("no such agent")} />;
  const remove = async () => {
    const ok = await confirm({
      title: `Delete ${a.name}?`,
      body: "Conversations and triggers that go straight to it stop working.",
      action: "Delete",
      destructive: true,
    });
    if (!ok) return;
    try {
      await api("DELETE", `/api/agents/${encodeURIComponent(a.name)}`);
      await queryClient.invalidateQueries({ queryKey: ["agents"] });
      goSaved("agents");
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  return (
    <Page className="max-w-3xl">
      <div className="flex items-center gap-2">
        <Button variant="ghost" size="icon" asChild>
          <a href={href("agents")} aria-label="Back">
            <ArrowLeft />
          </a>
        </Button>
        <h1 className="text-xl font-semibold">{isNew ? "New agent" : a.name}</h1>
        {!isNew && !a.fixed ? <RenameButton kind="agent" name={a.name} size="icon" onRenamed={(name) => goSaved("agents", name)} /> : null}
        <AgentBadges a={a} />
        {isNew ? null : (
          <div className="ml-auto flex flex-wrap items-center gap-2">
            <StoreUpdateButton kind="agent" id={a.name} onDone={onReload} />
            {a.fixed ? null : (
              <DuplicateButton
                what="agent"
                original={a.name}
                create={(copy) =>
                  api("POST", "/api/agents", {
                    name: copy,
                    description: a.description,
                    prompt: a.prompt,
                    model: a.model,
                    enabled: a.enabled,
                    builtin_tools: a.builtin_tools,
                    skills: a.skills,
                    connectors: a.connectors,
                    permissions: a.permissions ?? {},
                    available_to: a.available_to ?? null,
                    runs_on: a.runs_on ?? [],
                    host_access: a.host_access ?? "sandbox",
                  })
                }
                onDone={(copy) => {
                  void queryClient.invalidateQueries({ queryKey: ["agents"] });
                  goSaved("agents", copy);
                }}
              />
            )}
          </div>
        )}
      </div>
      <form
        className="space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate();
        }}
      >
        <Card>
          <CardContent className="space-y-4 pt-4 md:pt-5">
            {isNew ? (
              <Label>
                Name
                <Input required pattern="[a-z][a-z0-9-]*" placeholder="lower-case, e.g. travel" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
              </Label>
            ) : null}
            <Label>
              <span className="inline-flex items-center gap-1.5">
                Description <HelpTip label="About the description">{AGENT_HELP.description}</HelpTip>
              </span>
              <Textarea rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
              <Hint>How the orchestrator decides when to delegate to it.</Hint>
            </Label>
            <div className="flex flex-wrap items-end gap-4">
              <Label className="w-44">
                <span className="inline-flex items-center gap-1.5">
                  Model <HelpTip label="About the model">{AGENT_HELP.model}</HelpTip>
                </span>
                <NativeSelect value={form.model} onChange={(e) => setForm({ ...form, model: e.target.value })}>
                  {[...new Set([...MODELS, a.model || ""])].map((m) => (
                    <option key={m} value={m}>
                      {m || "default"}
                    </option>
                  ))}
                </NativeSelect>
              </Label>
              <label className="flex h-9 items-center gap-3 text-sm font-medium">
                <Switch checked={a.fixed || form.enabled} disabled={a.fixed} onCheckedChange={(enabled) => setForm({ ...form, enabled })} />
                Enabled{a.fixed ? " (fixed)" : ""}
                <HelpTip label="About enabled">{AGENT_HELP.enabled}</HelpTip>
              </label>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-1.5">
              Built-in tools <HelpTip label="About built-in tools">{AGENT_HELP.builtin}</HelpTip>
            </CardTitle>
            <CardDescription>{APPROVAL_HINT}</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-x-8 sm:grid-cols-2">
            {offered.map((t) => (
              <ToolCell key={t} approval={form.builtin.has(t) ? pick(t) : null}>
                <CheckRow label={t} checked={form.builtin.has(t)} onChange={(on) => setForm({ ...form, builtin: toggle(form.builtin, t, on) })} />
              </ToolCell>
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-1.5">
              Skills <HelpTip label="About skills">{AGENT_HELP.skills}</HelpTip>
            </CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-x-4 sm:grid-cols-3">
            {data.skills.length ? null : <span className="text-sm text-muted-foreground">none</span>}
            {data.skills.map((s) => (
              <CheckRow key={s.name} label={s.name} checked={form.skills.has(s.name)} onChange={(on) => setForm({ ...form, skills: toggle(form.skills, s.name, on) })} />
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-1.5">
              Connectors <HelpTip label="About connectors">{AGENT_HELP.connectors}</HelpTip>
            </CardTitle>
            <CardDescription>Every tool, or only the ones ticked. {APPROVAL_HINT}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {connectorList.map((c) => {
              const g = form.grants[c.name];
              const tools = [...new Set([...(c.tools ?? []), ...g.tools])].sort();
              return (
                <div key={c.name} className="rounded-lg border p-3">
                  <CheckRow
                    label={<span className="font-medium">{c.name}</span>}
                    checked={g.on}
                    onChange={(on) => setGrant(c.name, { on })}
                    hint={c.missing ? (admin ? "not configured" : "granted by an administrator; kept") : c.enabled ? undefined : "switched off"}
                  />
                  {g.on ? (
                    <div className="mt-2 space-y-2 pl-6">
                      <ToolCell approval={g.all ? pick(`mcp__${c.name}__*`) : null}>
                        <div className="flex gap-4 text-sm">
                          <label className="flex items-center gap-2">
                            <input type="radio" checked={g.all} onChange={() => setGrant(c.name, { all: true })} /> every tool
                          </label>
                          <label className="flex items-center gap-2">
                            <input type="radio" checked={!g.all} onChange={() => setGrant(c.name, { all: false })} /> only these
                          </label>
                        </div>
                      </ToolCell>
                      {!g.all ? (
                        tools.length && c.name === "aios" ? (
                          <AiosToolGroups
                            tools={tools}
                            selected={g.tools}
                            onChange={(ts, on) =>
                              setGrant(c.name, { tools: on ? [...new Set([...g.tools, ...ts])] : g.tools.filter((x) => !ts.includes(x)) })
                            }
                            renderTool={(t) => (
                              <ToolCell key={t} approval={g.tools.includes(t) ? pick(`mcp__${c.name}__${t}`) : null}>
                                <CheckRow
                                  label={<code className="text-xs break-all">{t}</code>}
                                  checked={g.tools.includes(t)}
                                  onChange={(on) => setGrant(c.name, { tools: on ? [...g.tools, t] : g.tools.filter((x) => x !== t) })}
                                />
                              </ToolCell>
                            )}
                          />
                        ) : tools.length ? (
                          <div className="grid gap-x-8 sm:grid-cols-2">
                            {tools.map((t) => (
                              <ToolCell key={t} approval={g.tools.includes(t) ? pick(`mcp__${c.name}__${t}`) : null}>
                                <CheckRow
                                  label={<code className="text-xs break-all">{t}</code>}
                                  checked={g.tools.includes(t)}
                                  onChange={(on) => setGrant(c.name, { tools: on ? [...g.tools, t] : g.tools.filter((x) => x !== t) })}
                                />
                              </ToolCell>
                            ))}
                          </div>
                        ) : (
                          <Input
                            value={g.text}
                            onChange={(e) => setGrant(c.name, { text: e.target.value })}
                            placeholder="tool names, comma separated (none seen yet)"
                          />
                        )
                      ) : null}
                      {c.settings ? <ConnectorSettings name={c.name} settings={c.settings} locked={c.locked ?? []} /> : null}
                    </div>
                  ) : null}
                </div>
              );
            })}
          </CardContent>
        </Card>
        <DataAccessCard rows={data.data_reach ?? []} values={form.data} admin={admin} onChange={setData} />
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-1.5">
              Available to <HelpTip label="About available to">{AGENT_HELP.available}</HelpTip>
            </CardTitle>
            <CardDescription>
              {isOrchestrator ? "The orchestrator is everyone's: it answers every message. Limit the agents it hands work to instead." : "Who may talk to this agent, or have it work for them."}
            </CardDescription>
          </CardHeader>
          {isOrchestrator ? null : (
            <CardContent>
              <AudiencePicker value={form.available} onChange={(v) => setForm((f) => ({ ...f, available: v }))} what="this agent" groups={data.groups} />
            </CardContent>
          )}
        </Card>
        {isOrchestrator ? null : (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-1.5">
              Runs on <HelpTip label="About runs on">{AGENT_HELP.runsOn}</HelpTip>
            </CardTitle>
              <CardDescription>
                Empty: in ai-os itself. With labels, it runs on a connected{" "}
                <a className="underline" href={href("settings", "runners")}>
                  runner
                </a>{" "}
                that has every one of them, and the orchestrator hands it work with run_remote_agent. Only an administrator changes this.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <Label>
                Runner labels
                <Input
                  disabled={!admin}
                  placeholder="e.g. mac, home"
                  value={form.runsOn}
                  onChange={(e) => setForm({ ...form, runsOn: e.target.value })}
                />
                <Hint>Comma separated; a runner's name works as the label runner:&lt;name&gt;.</Hint>
              </Label>
              {labelsOf(form.runsOn).length ? (
                <Label>
                  Access to the runner's computer
                  <NativeSelect disabled={!admin} value={form.hostAccess} onChange={(e) => setForm({ ...form, hostAccess: e.target.value as HostAccess })}>
                    {levels.map((h) => (
                      <option key={h.value} value={h.value}>
                        {h.label}
                        {ceiling >= 0 && RANK.indexOf(h.value) > ceiling ? " (more than any fitting runner allows)" : ""}
                      </option>
                    ))}
                  </NativeSelect>
                  <Hint>
                    {runners === undefined
                      ? null
                      : fitting.length
                        ? `Runners with these labels: ${fitting.map((r) => `${r.name} (up to ${r.max_host_access})`).join(", ")}. On each, the lower of the two applies. `
                        : "No runner has all these labels yet, so nothing limits the choice here; the runner's own limit applies once there is one. "}
                    Bash, ticked under Built-in tools, asks before each command unless set to No ask. Its connectors run in ai-os and are relayed to it there; what they return passes through that computer.
                  </Hint>
                </Label>
              ) : null}
            </CardContent>
          </Card>
        )}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-1.5">
              Prompt <HelpTip label="About prompt">{AGENT_HELP.prompt}</HelpTip>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <Textarea rows={16} className="font-mono text-xs md:text-xs" spellCheck={false} value={form.prompt} onChange={(e) => setForm({ ...form, prompt: e.target.value })} />
          </CardContent>
        </Card>
        {readOnly ? (
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm text-muted-foreground">A fixed agent: only an administrator changes it.</span>
            <HistoryButton kind="agents" id={a.name} />
          </div>
        ) : (
          <SaveBar
            dirty={dirty}
            busy={save.isPending}
            label={isNew ? "Create" : "Save"}
            onDiscard={() => setForm(fresh())}
            note="Applies to the next turn."
          >
            {!isNew && !a.fixed ? (
              <Button type="button" variant="ghost" className="text-destructive" onClick={remove}>
                Delete
              </Button>
            ) : null}
            {isNew ? null : <HistoryButton kind="agents" id={a.name} />}
          </SaveBar>
        )}
      </form>
    </Page>
  );
}

/** What a tool without a setting of its own gets; "mixed": a whole connector whose tools differ. */
type Fallback = ToolApproval | "mixed";

/** ai-os's own tools whose rules may ask anyway (messages, webhooks, data writes,
 * configuration changes), whatever is set here. */
const RULED = new Set(["send_message", "send_webhook", "data_put", "data_delete", "config_put", "config_delete"].map((t) => `mcp__aios__${t}`));

const SHORT: Record<Fallback, string> = { ask: "ask", allow: "no ask", deny: "denied", mixed: "per tool" };
const SAYS: Record<Fallback, string> = { ask: "asks", allow: "runs without asking", deny: "denied", mixed: "as set per tool" };
const APPROVAL_HINT = "Next to a ticked tool: whether a call asks a person first. Default follows Settings → Permissions.";

/** A tool's row: the tick on the left, its approval in a column of its own, so the
 * dropdowns line up whether a tool is ticked or not. */
function ToolCell({ approval, children }: { approval: ReactNode; children: ReactNode }) {
  return (
    <div className="grid grid-cols-[minmax(0,1fr)_8.5rem] items-center gap-2">
      <div className="min-w-0">{children}</div>
      <div>{approval}</div>
    </div>
  );
}

/** Whether a granted tool's calls ask a person first: Default (as Settings →
 * Approvals says; the tooltip tells what that is), Ask, or No ask. A tool denied
 * there for every agent says so instead. */
function ApprovalPick({ tool, value, fallback, admin, onChange }: { tool: string; value: ToolApproval | undefined; fallback: Fallback; admin: boolean; onChange: (v: ToolApproval | "") => void }) {
  if (fallback === "deny") {
    return (
      <span className="block text-center text-xs text-destructive" title="Denied under Settings → Permissions, for every agent">
        denied
      </span>
    );
  }
  const ruled = RULED.has(tool) && (value ?? fallback) === "allow";
  const title = `Default: ${SAYS[fallback]}.${ruled ? " ai-os's own rule for this tool may still ask." : ""}`;
  return (
    <NativeSelect
      aria-label={`Approval for ${tool}`}
      title={title}
      className={cn("h-7 w-full pr-6 pl-2 text-xs pointer-coarse:h-9", value === "ask" && "border-primary", value === "allow" && "border-warning")}
      value={value ?? ""}
      onChange={(e) => onChange(e.target.value as ToolApproval | "")}
    >
      <option value="">Default: {SHORT[fallback]}</option>
      <option value="ask">Ask</option>
      <option value="allow" disabled={!admin && value !== "allow"}>
        No ask
      </option>
    </NativeSelect>
  );
}

const DATA_LABEL: Record<DataAccess, string> = { none: "No access", read: "Read", ask: "Read, write after a yes", write: "Read and write" };
const WRITE_ASKS: Record<DataReachRow["approval"], (approver: string) => string> = {
  none: () => "",
  shared: (p) => `A write to a document shared with others still asks (${p}).`,
  always: (p) => `Every write still asks (${p}).`,
};

/** What this agent may do with each collection of stored data. Not set, a
 * collection has the default from Settings → Permissions (aios.yaml), and says so;
 * set, it says it overrides that. No access in Settings holds for every agent;
 * without administer, an agent only gets less than the default. */
function DataAccessCard({
  rows,
  values,
  admin,
  onChange,
}: {
  rows: DataReachRow[];
  values: Record<string, DataAccess>;
  admin: boolean;
  onChange: (key: string, value: DataAccess | "") => void;
}) {
  const rank = (v: DataAccess) => DATA_ACCESS.indexOf(v);
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex items-center gap-1.5">
          Data access <HelpTip label="About data access">{AGENT_HELP.data}</HelpTip>
        </CardTitle>
        <CardDescription>
          What this agent may do with ai-os's stored data through its data tools. The default is what{" "}
          <a className="underline" href={href("settings", "permissions")}>
            Settings → Permissions
          </a>{" "}
          give every agent; No access there holds for every agent.{admin ? "" : " You can only give an agent less than the default."}
        </CardDescription>
      </CardHeader>
      <CardContent className="divide-y">
        {rows.map((r) => {
          const key = `data:${r.collection}`;
          const own = values[key];
          const blocked = r.global === "none";
          const owned = r.owned ? "Only the current user's documents and those shared with them. " : "";
          const effective = blocked ? "none" : (own ?? r.global);
          const asks = effective === "write" ? WRITE_ASKS[r.approval](r.approver) : "";
          return (
            <div key={r.collection} className="grid grid-cols-[minmax(0,1fr)_11rem] items-center gap-2 py-2">
              <div className="min-w-0 text-sm">
                <code>{r.collection}</code>
                <span className={cn("ml-2 text-xs", own && !blocked ? "font-medium text-primary" : "text-muted-foreground")}>
                  {blocked ? "No access for every agent (Settings)" : own ? `overrides the default (${DATA_LABEL[r.global]})` : "default applies"}
                </span>
                {owned || asks ? <span className="block text-xs text-muted-foreground">{`${owned}${asks}`}</span> : null}
              </div>
              {r.configurable ? (
                <NativeSelect
                  aria-label={`Data access to ${r.collection}`}
                  className={cn("h-7 w-full pr-6 pl-2 text-xs pointer-coarse:h-9", own && !blocked && "border-primary")}
                  value={own ?? ""}
                  disabled={blocked}
                  onChange={(e) => onChange(key, e.target.value as DataAccess | "")}
                >
                  <option value="">Default: {DATA_LABEL[r.global]}</option>
                  {DATA_ACCESS.map((v) => (
                    <option key={v} value={v} disabled={!admin && rank(v) > rank(r.global) && own !== v}>
                      {DATA_LABEL[v]}
                    </option>
                  ))}
                </NativeSelect>
              ) : (
                <span className="text-xs text-muted-foreground">{DATA_LABEL[r.global]} (fixed)</span>
              )}
            </div>
          );
        })}
      </CardContent>
    </Card>
  );
}

/** A code connector's settings where an agent uses it: read here, changed on the
 * connector, the locked ones never by an agent. */
function ConnectorSettings({ name, settings, locked }: { name: string; settings: Record<string, unknown>; locked: string[] }) {
  return (
    <div className="rounded-md border bg-muted/30 p-2 text-xs">
      <div className="mb-1 text-muted-foreground">
        Settings, changed on the{" "}
        <a className="underline" href={href("connectors")}>
          {name} connector
        </a>
      </div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5">
        {Object.entries(settings).map(([k, v]) => (
          <Fragment key={k}>
            <dt className="text-muted-foreground">{k.replace(/_/g, " ")}</dt>
            <dd className="font-mono">
              {typeof v === "object" ? JSON.stringify(v) : String(v)}
              {locked.includes(k) ? <span className="ml-2 font-sans text-muted-foreground">(locked)</span> : null}
            </dd>
          </Fragment>
        ))}
      </dl>
    </div>
  );
}
