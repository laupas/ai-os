import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Bot, ChevronDown, ChevronRight, ChevronsDownUp, ChevronsUpDown, Lock, Plus, Search } from "lucide-react";
import { AllowRulesList } from "@/components/allow-rules-list";
import { type CollapseCommand, CollapseCommands, CollapsibleCard } from "@/components/collapsible-card";
import { RenameButton } from "@/components/rename-button";
import { Fragment, lazy, Suspense, useState, type ReactNode } from "react";
import { toast } from "sonner";
import { byText, ListView } from "@/components/list-view";
import { AUDIENCE_KINDS, AudienceBadge, audienceKind, audienceKindLabel } from "@/components/audience-badge";
import { ErrorBox, Loading, Page, PageHeader } from "@/components/page";
import { HistoryButton } from "@/components/history-button";
import { DuplicateButton } from "@/components/duplicate-button";
import { InstalledVersion } from "@/components/installed-version";
import { StoreUpdateButton } from "@/components/store-update-button";
import { SaveBar } from "@/components/save-bar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { CheckRow } from "@/components/ui/checkbox";
import { HelpTip } from "@/components/ui/help-tip";
import { Hint, Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import { AgentHelp } from "@/pages/agent-help";
import { Switch } from "@/components/ui/switch";
import { AudiencePicker } from "@/components/audience-picker";
import { AiosToolGroups } from "@/pages/aios-tool-groups";
import { api, DATA_ACCESS, type Agent, type AgentsData, type DataAccess, type DataReachRow, type HostAccess, type RunnersData, type ToolApproval } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { goSaved, href } from "@/lib/router";
import { can, useMe } from "@/lib/use-me";
import { cn } from "@/lib/utils";
import { tr, useT } from "@/i18n/i18n";
import { approvalRulesMessages } from "@/i18n/messages/approval-rules";
import { agentsPageMessages } from "@/i18n/messages/agents-page";
import { commonMessages } from "@/i18n/messages/common";
import { saveBarMessages } from "@/i18n/messages/save-bar";

const CodeEditor = lazy(() => import("@/components/code-editor"));

// Which agent may use which built-in tool, skill and connector. ai-os enforces it in
// code on every tool call; a change applies to the next turn, no restart.

const MODELS = ["", "sonnet", "opus", "haiku"];
const HOST_ACCESS: { value: HostAccess; label: "hostSandbox" | "hostFiles" | "hostShell" | "hostFull" }[] = [
  { value: "sandbox", label: "hostSandbox" },
  { value: "files", label: "hostFiles" },
  { value: "shell", label: "hostShell" },
  { value: "full", label: "hostFull" },
];
const RANK: HostAccess[] = ["sandbox", "files", "shell", "full"];
const labelsOf = (text: string) => [...new Set(text.split(/[\s,]+/).map((t) => t.trim()).filter(Boolean))];

export const useAgents = (options?: { enabled?: boolean }) =>
  useQuery({ queryKey: ["agents"], queryFn: () => api<AgentsData>("GET", "/api/agents"), ...options });

function AgentBadges({ a }: { a: Agent }) {
  const t = useT(agentsPageMessages);
  return (
    <>
      {a.fixed ? <Badge variant="secondary">{t("fixed")}</Badge> : null}
      {!a.enabled ? <Badge variant="destructive">{t("off")}</Badge> : null}
      {a.runs_on?.length ? <Badge variant="outline" title={t("runsOnTitle", { labels: a.runs_on.join(", ") })}>{t("runnerBadge", { labels: a.runs_on.join(", ") })}</Badge> : null}
      {a.name ? <InstalledVersion kind="agent" id={a.name} /> : null}
    </>
  );
}

export function AgentsPage({ name }: { name?: string }) {
  const t = useT(agentsPageMessages);
  const c = useT(commonMessages);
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
            {t("title")} <HelpTip label={t("aboutAgents")}><AgentHelp topic="page" /></HelpTip>
          </span>
        }
        description={t("description")}
        actions={
          <Button asChild>
            <a href={href("agents", "new")}>
              <Plus /> {t("newAgent")}
            </a>
          </Button>
        }
      />
      <ListView
        items={data.agents}
        noun={t("noun")}
        keyOf={(a) => a.name}
        text={(a) => `${a.name} ${a.description}`}
        facets={[
          { label: t("facetStates"), value: (a) => (a.enabled ? "on" : "off"), options: ["on", "off"], optionLabel: (v) => (v === "on" ? c("on") : c("off")) },
          { label: t("facetModels"), value: (a) => a.model || "default", optionLabel: (v) => (v === "default" ? t("defaultOption") : v) },
          { label: t("facetSkills"), value: (a) => a.skills },
          { label: t("facetConnectors"), value: (a) => Object.keys(a.connectors) },
          // The orchestrator answers everyone, whatever its list says.
          { label: t("facetAudiences"), value: (a) => (a.name === data.orchestrator ? "everyone" : audienceKind(a.available_to)), options: AUDIENCE_KINDS, optionLabel: audienceKindLabel },
        ]}
        sorts={[{ label: c("name"), compare: byText((a: Agent) => a.name) }]}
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
                    <Badge variant="outline">{a.model || t("defaultModel")}</Badge>
                    {a.builtin_tools.length ? <Badge variant="outline">{t("toolCount", { count: a.builtin_tools.length })}</Badge> : null}
                    {a.skills.map((s) => (
                      <Badge key={s} variant="secondary">
                        {s}
                      </Badge>
                    ))}
                    {Object.entries(a.connectors).map(([name, tools]) => (
                      <Badge key={name} variant={configured.has(name) ? "outline" : "destructive"} title={configured.has(name) ? "" : t("notConfigured")}>
                        {name} · {tools === null ? t("all") : tools.length}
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
  const rules = useT(approvalRulesMessages);
  const t = useT(agentsPageMessages);
  const common = useT(commonMessages);
  const saveBar = useT(saveBarMessages);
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
  // The granted ones first, by the grants as saved, so ticking one does not move it.
  const connectorList = [
    ...data.connectors.map((c) => ({ ...c, missing: false })),
    ...Object.keys(a?.connectors ?? {})
      .filter((c) => !known.has(c))
      .map((c) => ({ name: c, enabled: false, tools: null as string[] | null, missing: true, settings: undefined, locked: undefined, descriptions: undefined })),
  ].sort((x, y) => Number(y.name in (a?.connectors ?? {})) - Number(x.name in (a?.connectors ?? {})) || x.name.localeCompare(y.name));
  const [query, setQuery] = useState("");
  const [onlyGranted, setOnlyGranted] = useState(false);
  const [command, setCommand] = useState<CollapseCommand | null>(null);
  const order = (open: boolean, key?: string) => setCommand((c) => ({ n: (c?.n ?? 0) + 1, open, key }));
  const fresh = () => ({
    name: "",
    description: a?.description ?? "",
    prompt: a?.prompt ?? "",
    model: a?.model ?? "",
    enabled: a?.enabled ?? true,
    available: (a?.available_to ?? null) as string[] | null,
    runsOn: (a?.runs_on ?? []).join(", "),
    hostAccess: (a?.host_access ?? "sandbox") as HostAccess,
    proposeSkills: a?.propose_skills ?? false,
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
  // Only an administrator adds these; an agent manager may still take one away.
  const adminOnly = new Set(data.admin_only_tools ?? []);
  const lockedFor = (tool: string) => !admin && adminOnly.has(tool) && !(a?.builtin_tools ?? []).includes(tool);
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
  const pick = (tool: string, disabled = false) => (
    <ApprovalPick tool={tool} value={form.approvals[tool]} fallback={fallback(tool)} admin={admin} disabled={disabled} onChange={(v) => setApproval(tool, v)} />
  );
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
      // The default is not written down, so the agent keeps following it.
      propose_skills: f.proposeSkills ? true : null,
    };
  };
  // Lists of names and the keys of a mapping, in any order, are the same.
  const norm = (value: unknown) =>
    JSON.stringify(value, (_key, v) =>
      Array.isArray(v) && v.every((x) => typeof x === "string")
        ? [...v].sort()
        : v && typeof v === "object" && !Array.isArray(v)
          ? Object.fromEntries(Object.entries(v).sort(([x], [y]) => x.localeCompare(y)))
          : v,
    ) ?? "";
  const snapshot = (f: ReturnType<typeof fresh>) => (a ? norm({ name: f.name, ...toBody(f, a) }) : "");
  const dirty = !readOnly && snapshot(form) !== snapshot(fresh());
  // Which sections hold the changes, so a folded one still says it has some.
  const parts = (f: ReturnType<typeof fresh>): Record<Section, unknown> => {
    const b = toBody(f, a!);
    const perms = (keep: (k: string) => boolean) => Object.fromEntries(Object.entries(b.permissions).filter(([k]) => keep(k)));
    return {
      builtin: [b.builtin_tools, perms((k) => !k.startsWith("mcp__") && !k.startsWith("data:"))],
      skills: b.skills,
      connectors: [b.connectors, perms((k) => k.startsWith("mcp__"))],
      data: perms((k) => k.startsWith("data:")),
      available: b.available_to,
      runsOn: [b.runs_on, b.host_access],
      prompt: b.prompt,
    };
  };
  const changed = new Set<Section>();
  if (dirty && a) {
    const now = parts(form);
    const was = parts(fresh());
    for (const k of SECTIONS) if (norm(now[k]) !== norm(was[k])) changed.add(k);
  }
  // How many granted tools ask first, and how many were set to run without asking.
  const approvalCount = (tools: string[]) => {
    let ask = 0;
    let noAsk = 0;
    for (const tool of tools) {
      const own = form.approvals[tool];
      const fb = fallback(tool);
      if (fb === "deny") continue;
      if ((own ?? fb) === "ask") ask++;
      if (own === "allow") noAsk++;
    }
    return { ask, noAsk };
  };
  const builtinApprovals = approvalCount(offered.filter((x) => form.builtin.has(x)));
  const connectorApprovals = approvalCount(
    connectorList.flatMap((c) => {
      const g = form.grants[c.name];
      if (!g.on) return [];
      if (g.all) return [`mcp__${c.name}__*`];
      const names = c.tools && c.tools.length ? g.tools : g.text.split(",").map((x) => x.trim()).filter(Boolean);
      return names.map((x) => `mcp__${c.name}__${x}`);
    }),
  );
  const saved = a?.connectors ?? {};
  const sections = SECTIONS.filter((k) => !(k === "runsOn" && isOrchestrator));

  const save = useMutation({
    mutationFn: async () => {
      if (!a) throw new Error(t("noSuchAgent"));
      const body = toBody(form, a);
      if (isNew) return api("POST", "/api/agents", { ...body, name: form.name.trim() });
      return api("PUT", `/api/agents/${encodeURIComponent(a.name)}`, body);
    },
    onSuccess: () => {
      toast.success(t("savedNextTurn"));
      void queryClient.invalidateQueries({ queryKey: ["agents"] });
      if (isNew) goSaved("agents", form.name.trim());
    },
    onError: (e) => toast.error(e.message),
  });

  if (!a) return <ErrorBox error={new Error(t("noSuchAgent"))} />;
  const remove = async () => {
    const ok = await confirm({
      title: t("deleteTitle", { name: a.name }),
      body: t("deleteBody"),
      action: common("delete"),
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
    <CollapseCommands value={command}>
    <Page className="max-w-3xl">
      <div className="flex flex-wrap items-center gap-2">
        <Button variant="ghost" size="icon" asChild>
          <a href={href("agents")} aria-label={common("back")}>
            <ArrowLeft />
          </a>
        </Button>
        <h1 className="min-w-0 text-xl font-semibold wrap-anywhere">{isNew ? t("newAgent") : a.name}</h1>
        {!isNew && !a.fixed ? <RenameButton kind="agent" name={a.name} size="icon" onRenamed={(name) => goSaved("agents", name)} /> : null}
        <AgentBadges a={a} />
        {isNew ? null : (
          <div className="ml-auto flex flex-wrap items-center gap-2">
            <StoreUpdateButton kind="agent" id={a.name} onDone={onReload} />
            {a.fixed ? null : (
              <DuplicateButton
                what={t("duplicateWhat")}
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
                    propose_skills: a.propose_skills ?? null,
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
      <nav aria-label={t("sections")} className="sticky top-0 z-10 flex items-center gap-1 rounded-lg border bg-background/95 p-1 backdrop-blur supports-backdrop-filter:bg-background/80">
        <div className="flex min-w-0 flex-1 gap-1 overflow-x-auto">
          {sections.map((k) => (
            <Button key={k} type="button" size="sm" variant="ghost" className="h-7 shrink-0 gap-1.5 px-2 text-xs" onClick={() => order(true, `agent.${k}`)}>
              {t(SECTION_LABEL[k])}
              {changed.has(k) ? <span className="size-1.5 rounded-full bg-warning" title={saveBar("unsaved")} /> : null}
            </Button>
          ))}
        </div>
        <Button type="button" size="icon" variant="ghost" className="size-7 shrink-0" title={t("expandAll")} aria-label={t("expandAll")} onClick={() => order(true)}>
          <ChevronsUpDown />
        </Button>
        <Button type="button" size="icon" variant="ghost" className="size-7 shrink-0" title={t("collapseAll")} aria-label={t("collapseAll")} onClick={() => order(false)}>
          <ChevronsDownUp />
        </Button>
      </nav>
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
                {common("name")}
                <Input required pattern="[a-z][a-z0-9-]*" placeholder={t("namePlaceholder")} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
              </Label>
            ) : null}
            <Label>
              <span className="inline-flex items-center gap-1.5">
                {common("description")} <HelpTip label={t("aboutDescription")}><AgentHelp topic="description" /></HelpTip>
              </span>
              <Textarea rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
              <Hint>{t("descriptionHint")}</Hint>
            </Label>
            <div className="flex flex-wrap items-end gap-4">
              <Label className="w-44">
                <span className="inline-flex items-center gap-1.5">
                  {t("model")} <HelpTip label={t("aboutModel")}><AgentHelp topic="model" /></HelpTip>
                </span>
                <NativeSelect value={form.model} onChange={(e) => setForm({ ...form, model: e.target.value })}>
                  {[...new Set([...MODELS, a.model || ""])].map((m) => (
                    <option key={m} value={m}>
                      {m || t("defaultOption")}
                    </option>
                  ))}
                </NativeSelect>
              </Label>
              <label className="flex h-9 items-center gap-3 text-sm font-medium">
                <Switch checked={a.fixed || form.enabled} disabled={a.fixed} onCheckedChange={(enabled) => setForm({ ...form, enabled })} />
                {a.fixed ? t("enabledFixed") : common("enabled")}
                <HelpTip label={t("aboutEnabled")}><AgentHelp topic="enabled" /></HelpTip>
              </label>
              <label className="flex h-9 items-center gap-3 text-sm font-medium">
                <Switch checked={form.proposeSkills} disabled={readOnly} onCheckedChange={(proposeSkills) => setForm({ ...form, proposeSkills })} />
                {t("proposesSkills")}
                <HelpTip label={t("aboutProposals")}><AgentHelp topic="proposals" /></HelpTip>
              </label>
            </div>
          </CardContent>
        </Card>
        <CollapsibleCard
          storageKey="agent.builtin"
          title={t("builtinTools")}
          summary={
            <>
              <CountBadge on={offered.filter((x) => form.builtin.has(x)).length} total={offered.length} />
              <ApprovalBadges {...builtinApprovals} />
              <Unsaved on={changed.has("builtin")} />
            </>
          }
          actions={<HelpTip label={t("aboutBuiltin")}><AgentHelp topic="builtin" /></HelpTip>}
        >
          <p className="text-sm text-muted-foreground">{t("approvalHint")}</p>
          <div className="grid gap-x-8 sm:grid-cols-2">
            {offered.map((tool) => (
              <ToolCell key={tool} approval={form.builtin.has(tool) ? pick(tool, !admin && adminOnly.has(tool)) : null}>
                <CheckRow
                  label={
                    <span className="inline-flex items-center gap-1.5">
                      {tool}
                      {adminOnly.has(tool) ? <Lock className="size-3 text-muted-foreground" aria-label={t("adminOnlyTool")} /> : null}
                    </span>
                  }
                  checked={form.builtin.has(tool)}
                  disabled={lockedFor(tool)}
                  onChange={(on) => setForm({ ...form, builtin: toggle(form.builtin, tool, on) })}
                />
              </ToolCell>
            ))}
          </div>
          {offered.some((x) => adminOnly.has(x)) ? (
            <p className="flex items-start gap-1.5 text-xs text-muted-foreground">
              <Lock className="mt-0.5 size-3 shrink-0" />
              <span>{admin ? t("adminOnlyHintAdmin") : t("adminOnlyHint")}</span>
            </p>
          ) : null}
        </CollapsibleCard>
        <CollapsibleCard
          storageKey="agent.skills"
          title={t("skills")}
          summary={
            <>
              <NameBadges names={data.skills.map((s) => s.name).filter((s) => form.skills.has(s))} />
              <Unsaved on={changed.has("skills")} />
            </>
          }
          actions={<HelpTip label={t("aboutSkills")}><AgentHelp topic="skills" /></HelpTip>}
        >
          <div className="grid grid-cols-2 gap-x-4 sm:grid-cols-3">
            {data.skills.length ? null : <span className="text-sm text-muted-foreground">{common("none")}</span>}
            {data.skills.map((s) => (
              <CheckRow key={s.name} label={s.name} checked={form.skills.has(s.name)} onChange={(on) => setForm({ ...form, skills: toggle(form.skills, s.name, on) })} />
            ))}
          </div>
        </CollapsibleCard>
        <CollapsibleCard
          storageKey="agent.connectors"
          title={t("connectors")}
          summary={
            <>
              <NameBadges names={connectorList.filter((c) => form.grants[c.name].on).map((c) => c.name)} />
              <ApprovalBadges {...connectorApprovals} />
              <Unsaved on={changed.has("connectors")} />
            </>
          }
          actions={<HelpTip label={t("aboutConnectors")}><AgentHelp topic="connectors" /></HelpTip>}
        >
          <p className="text-sm text-muted-foreground">{t("connectorsDescription", { hint: t("approvalHint") })}</p>
          {connectorList.length > 3 ? (
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              <div className="relative min-w-48 flex-1">
                <Search className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-muted-foreground" />
                <Input type="search" className="pl-8" placeholder={t("filterTools")} aria-label={t("filterTools")} value={query} onChange={(e) => setQuery(e.target.value)} />
              </div>
              <label className="flex items-center gap-2 text-sm">
                <Switch checked={onlyGranted} onCheckedChange={setOnlyGranted} />
                {t("onlyGranted")}
              </label>
            </div>
          ) : null}
          {(() => {
            // "Only granted" keeps a connector just unticked, so it does not vanish under the pointer.
            const shown = connectorList.filter(
              (c) =>
                (!onlyGranted || form.grants[c.name].on || c.name in saved) &&
                matches(query, c.name, [...(c.tools ?? []), ...form.grants[c.name].tools, ...Object.values(c.descriptions ?? {})]),
            );
            if (!shown.length) return <p className="text-sm text-muted-foreground">{t("noMatch")}</p>;
            return (
              <div className="space-y-2">
                {shown.map((c) => (
                  <ConnectorGrantRow
                    key={c.name}
                    c={c}
                    g={form.grants[c.name]}
                    query={query}
                    admin={admin}
                    pick={pick}
                    setGrant={(patch) => setGrant(c.name, patch)}
                  />
                ))}
              </div>
            );
          })()}
        </CollapsibleCard>
        <DataAccessCard rows={data.data_reach ?? []} values={form.data} admin={admin} unsaved={changed.has("data")} onChange={setData} />
        <CollapsibleCard
          storageKey="agent.available"
          title={t("availableTo")}
          summary={
            <>
              <AudienceBadge value={isOrchestrator ? ["everyone"] : form.available} groups={data.groups} />
              <Unsaved on={changed.has("available")} />
            </>
          }
          actions={<HelpTip label={t("aboutAvailable")}><AgentHelp topic="available" /></HelpTip>}
        >
          <p className="text-sm text-muted-foreground">{isOrchestrator ? t("orchestratorEveryone") : t("whoMayTalk")}</p>
          {isOrchestrator ? null : (
            <AudiencePicker value={form.available} onChange={(v) => setForm((f) => ({ ...f, available: v }))} what={t("thisAgent")} groups={data.groups} />
          )}
        </CollapsibleCard>
        {isOrchestrator ? null : (
          <CollapsibleCard
            storageKey="agent.runsOn"
            title={t("runsOn")}
            summary={
              <>
              <Unsaved on={changed.has("runsOn")} />
              {wantedLabels.length ? (
                <>
                  <Badge variant="outline">{wantedLabels.join(", ")}</Badge>
                  <Badge variant="secondary">{form.hostAccess}</Badge>
                </>
              ) : (
                <Badge variant="secondary">{t("inAios")}</Badge>
              )}
              </>
            }
            actions={<HelpTip label={t("aboutRunsOn")}><AgentHelp topic="runsOn" /></HelpTip>}
          >
            <p className="text-sm text-muted-foreground">
              {t.rich("runsOnDescription", {
                runner: (
                  <a className="underline" href={href("settings", "runners")}>
                    {t("runnerLink")}
                  </a>
                ),
              })}
            </p>
            <Label>
              {t("runnerLabels")}
              <Input
                disabled={!admin}
                placeholder={t("runnerLabelsPlaceholder")}
                value={form.runsOn}
                onChange={(e) => setForm({ ...form, runsOn: e.target.value })}
              />
              <Hint>{t("runnerLabelsHint")}</Hint>
            </Label>
            {wantedLabels.length ? (
              <Label>
                {t("hostAccess")}
                <NativeSelect disabled={!admin} value={form.hostAccess} onChange={(e) => setForm({ ...form, hostAccess: e.target.value as HostAccess })}>
                  {levels.map((h) => (
                    <option key={h.value} value={h.value}>
                      {t(h.label)}
                      {ceiling >= 0 && RANK.indexOf(h.value) > ceiling ? t("moreThanAllowed") : ""}
                    </option>
                  ))}
                </NativeSelect>
                <Hint>
                  {runners === undefined
                    ? null
                    : fitting.length
                      ? t("fittingRunners", { list: fitting.map((r) => t("runnerUpTo", { name: r.name, level: r.max_host_access })).join(", ") })
                      : t("noFittingRunner")}
                  {t("bashHint")}
                </Hint>
              </Label>
            ) : null}
          </CollapsibleCard>
        )}
        <CollapsibleCard
          storageKey="agent.prompt"
          defaultOpen
          title={t("prompt")}
          summary={
            <>
              <Badge variant="secondary">{t("lineCount", { count: form.prompt ? form.prompt.split("\n").length : 0 })}</Badge>
              <Unsaved on={changed.has("prompt")} />
            </>
          }
          actions={<HelpTip label={t("aboutPrompt")}><AgentHelp topic="prompt" /></HelpTip>}
        >
          {/* Markdown, highlighted; the box can be pulled taller at its corner. */}
          <div className="h-[28rem] min-h-40 resize-y overflow-hidden rounded-md border">
            <Suspense fallback={<Loading />}>
              <CodeEditor path="prompt.md" value={form.prompt} readOnly={readOnly} onChange={(prompt) => setForm((f) => ({ ...f, prompt }))} />
            </Suspense>
          </div>
        </CollapsibleCard>
        {readOnly ? (
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm text-muted-foreground">{t("fixedReadOnly")}</span>
            <HistoryButton kind="agents" id={a.name} />
          </div>
        ) : (
          <SaveBar
            dirty={dirty}
            busy={save.isPending}
            label={isNew ? common("create") : common("save")}
            onDiscard={() => setForm(fresh())}
            note={t("appliesNextTurn")}
          >
            {!isNew && !a.fixed ? (
              <Button type="button" variant="ghost" className="text-destructive" onClick={remove}>
                {common("delete")}
              </Button>
            ) : null}
            {isNew ? null : <HistoryButton kind="agents" id={a.name} />}
          </SaveBar>
        )}
      </form>
      {isNew ? null : (
        <AllowRulesList
          filter={`agent=${encodeURIComponent(a.name)}`}
          description={rules("agentRulesDescription")}
          hideWhenEmpty
        />
      )}
    </Page>
    </CollapseCommands>
  );
}

/** What a tool without a setting of its own gets; "mixed": a whole connector whose tools differ. */
type Fallback = ToolApproval | "mixed";

/** ai-os's own tools whose rules may ask anyway (messages, webhooks, data writes,
 * configuration changes), whatever is set here. */
const RULED = new Set(["send_message", "send_webhook", "data_put", "data_delete", "config_put", "config_delete"].map((t) => `mcp__aios__${t}`));

const SHORT = { ask: "shortAsk", allow: "shortAllow", deny: "shortDeny", mixed: "shortMixed" } as const satisfies Record<Fallback, string>;
const SAYS = { ask: "saysAsk", allow: "saysAllow", deny: "saysDeny", mixed: "saysMixed" } as const satisfies Record<Fallback, string>;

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
function ApprovalPick({
  tool,
  value,
  fallback,
  admin,
  disabled = false,
  onChange,
}: {
  tool: string;
  value: ToolApproval | undefined;
  fallback: Fallback;
  admin: boolean;
  disabled?: boolean;
  onChange: (v: ToolApproval | "") => void;
}) {
  const t = useT(agentsPageMessages);
  if (fallback === "deny") {
    return (
      <span className="block text-center text-xs text-destructive" title={t("deniedTitle")}>
        {t("deniedShort")}
      </span>
    );
  }
  const ruled = RULED.has(tool) && (value ?? fallback) === "allow";
  const title = `${t("defaultSays", { says: t(SAYS[fallback]) })}${ruled ? t("ruledMayAsk") : ""}`;
  return (
    <NativeSelect
      aria-label={t("approvalFor", { tool })}
      title={title}
      className={cn("h-7 w-full pr-6 pl-2 text-xs pointer-coarse:h-9", value === "ask" && "border-primary", value === "allow" && "border-warning")}
      value={value ?? ""}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value as ToolApproval | "")}
    >
      <option value="">{t("defaultOptionValue", { value: t(SHORT[fallback]) })}</option>
      <option value="ask">{t("ask")}</option>
      <option value="allow" disabled={!admin && value !== "allow"}>
        {t("noAsk")}
      </option>
    </NativeSelect>
  );
}

const DATA_LABEL = { none: "dataNone", read: "dataRead", ask: "dataAsk", write: "dataWrite" } as const satisfies Record<DataAccess, string>;
// Called at render, so the language is the current one.
const WRITE_ASKS: Record<DataReachRow["approval"], (approver: string) => string> = {
  none: () => "",
  shared: (p) => tr(agentsPageMessages)("writeAsksShared", { approver: p }),
  always: (p) => tr(agentsPageMessages)("writeAsksAlways", { approver: p }),
};

/** What this agent may do with each collection of stored data. Not set, a
 * collection has the default from Settings → Permissions (aios.yaml), and says so;
 * set, it says it overrides that. No access in Settings holds for every agent;
 * without administer, an agent only gets less than the default. */
function DataAccessCard({
  rows,
  values,
  admin,
  unsaved,
  onChange,
}: {
  rows: DataReachRow[];
  values: Record<string, DataAccess>;
  admin: boolean;
  unsaved: boolean;
  onChange: (key: string, value: DataAccess | "") => void;
}) {
  const t = useT(agentsPageMessages);
  const rank = (v: DataAccess) => DATA_ACCESS.indexOf(v);
  const overrides = rows.filter((r) => r.global !== "none" && values[`data:${r.collection}`]).length;
  return (
    <CollapsibleCard
      storageKey="agent.data"
      title={t("dataAccess")}
      summary={
        <>
          <Badge variant={overrides ? "outline" : "secondary"}>{overrides ? t("overrideCount", { count: overrides }) : t("defaultsOnly")}</Badge>
          <Unsaved on={unsaved} />
        </>
      }
      actions={<HelpTip label={t("aboutData")}><AgentHelp topic="data" /></HelpTip>}
    >
        <p className="text-sm text-muted-foreground">
          {t.rich("dataDescription", {
            link: (
              <a className="underline" href={href("settings", "permissions")}>
                {t("settingsPermissions")}
              </a>
            ),
          })}
          {admin ? "" : t("onlyLess")}
        </p>
      <div className="divide-y">
        {rows.map((r) => {
          const key = `data:${r.collection}`;
          const own = values[key];
          const blocked = r.global === "none";
          const owned = r.owned ? t("ownedOnly") : "";
          const effective = blocked ? "none" : (own ?? r.global);
          const asks = effective === "write" ? WRITE_ASKS[r.approval](r.approver) : "";
          return (
            <div key={r.collection} className="grid grid-cols-[minmax(0,1fr)_11rem] items-center gap-2 py-2">
              <div className="min-w-0 text-sm">
                <code>{r.collection}</code>
                <span className={cn("ml-2 text-xs", own && !blocked ? "font-medium text-primary" : "text-muted-foreground")}>
                  {blocked ? t("blockedEveryone") : own ? t("overridesDefault", { label: t(DATA_LABEL[r.global]) }) : t("defaultApplies")}
                </span>
                {owned || asks ? <span className="block text-xs text-muted-foreground">{`${owned}${asks}`}</span> : null}
              </div>
              {r.configurable ? (
                <NativeSelect
                  aria-label={t("dataAccessTo", { collection: r.collection })}
                  className={cn("h-7 w-full pr-6 pl-2 text-xs pointer-coarse:h-9", own && !blocked && "border-primary")}
                  value={own ?? ""}
                  disabled={blocked}
                  onChange={(e) => onChange(key, e.target.value as DataAccess | "")}
                >
                  <option value="">{t("defaultOptionValue", { value: t(DATA_LABEL[r.global]) })}</option>
                  {DATA_ACCESS.map((v) => (
                    <option key={v} value={v} disabled={!admin && rank(v) > rank(r.global) && own !== v}>
                      {t(DATA_LABEL[v])}
                    </option>
                  ))}
                </NativeSelect>
              ) : (
                <span className="text-xs text-muted-foreground">{t("fixedValue", { label: t(DATA_LABEL[r.global]) })}</span>
              )}
            </div>
          );
        })}
      </div>
    </CollapsibleCard>
  );
}

/** A code connector's settings where an agent uses it: read here, changed on the
 * connector, the locked ones never by an agent. */
function ConnectorSettings({ name, settings, locked }: { name: string; settings: Record<string, unknown>; locked: string[] }) {
  const t = useT(agentsPageMessages);
  return (
    <div className="rounded-md border bg-muted/30 p-2 text-xs">
      <div className="mb-1 text-muted-foreground">
        {t.rich("settingsChangedOn", {
          link: (
            <a className="underline" href={href("connectors")}>
              {t("connectorLink", { name })}
            </a>
          ),
        })}
      </div>
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-0.5">
        {Object.entries(settings).map(([k, v]) => (
          <Fragment key={k}>
            <dt className="text-muted-foreground">{k.replace(/_/g, " ")}</dt>
            <dd className="font-mono wrap-anywhere">
              {typeof v === "object" ? JSON.stringify(v) : String(v)}
              {locked.includes(k) ? <span className="ml-2 font-sans text-muted-foreground">{t("locked")}</span> : null}
            </dd>
          </Fragment>
        ))}
      </dl>
    </div>
  );
}

/** The folding sections of an agent, in page order; each card's storage key is `agent.<section>`. */
const SECTIONS = ["builtin", "skills", "connectors", "data", "available", "runsOn", "prompt"] as const;
type Section = (typeof SECTIONS)[number];
const SECTION_LABEL = {
  builtin: "builtinTools",
  skills: "skills",
  connectors: "connectors",
  data: "dataAccess",
  available: "availableTo",
  runsOn: "runsOn",
  prompt: "prompt",
} as const satisfies Record<Section, string>;

/** A folded section with changes not saved yet. */
function Unsaved({ on }: { on: boolean }) {
  const saveBar = useT(saveBarMessages);
  return on ? <Badge variant="warning">{saveBar("unsaved")}</Badge> : null;
}

/** How many granted tools ask a person first, and how many were set to No ask. */
function ApprovalBadges({ ask, noAsk }: { ask: number; noAsk: number }) {
  const t = useT(agentsPageMessages);
  return (
    <>
      {ask ? <Badge variant="outline" title={t("askCountTitle")}>{t("askCount", { count: ask })}</Badge> : null}
      {noAsk ? <Badge variant="warning" title={t("noAskCountTitle")}>{t("noAskCount", { count: noAsk })}</Badge> : null}
    </>
  );
}

/** Whether a connector, or one of its tools, matches the filter. */
function matches(query: string, name: string, tools: string[]) {
  const q = query.trim().toLowerCase();
  return !q || name.toLowerCase().includes(q) || tools.some((x) => x.toLowerCase().includes(q));
}

/** How many of a list are ticked, for a folded card's header. */
function CountBadge({ on, total }: { on: number; total: number }) {
  return <Badge variant={on ? "outline" : "secondary"}>{`${on} / ${total}`}</Badge>;
}

/** The ticked names for a folded card's header: the first few, then how many more. */
function NameBadges({ names, max = 5 }: { names: string[]; max?: number }) {
  const common = useT(commonMessages);
  if (!names.length) return <Badge variant="secondary">{common("none")}</Badge>;
  return (
    <>
      {names.slice(0, max).map((n) => (
        <Badge key={n} variant="outline">
          {n}
        </Badge>
      ))}
      {names.length > max ? <Badge variant="secondary">{`+${names.length - max}`}</Badge> : null}
    </>
  );
}

type ConnectorRow = {
  name: string;
  enabled: boolean;
  tools: string[] | null;
  missing: boolean;
  settings?: Record<string, unknown>;
  locked?: string[];
  /** What each tool says it does, from the connector's last tool lookup. */
  descriptions?: Record<string, string>;
};

/** One connector under Connectors: its tick, and once granted what it grants in a
 * line; its tools fold out on demand, or by themselves while the filter is in use. */
function ConnectorGrantRow({
  c,
  g,
  query,
  admin,
  pick,
  setGrant,
}: {
  c: ConnectorRow;
  g: Grant;
  query: string;
  admin: boolean;
  pick: (tool: string) => ReactNode;
  setGrant: (patch: Partial<Grant>) => void;
}) {
  const t = useT(agentsPageMessages);
  const [open, setOpen] = useState(false);
  const all = [...new Set([...(c.tools ?? []), ...g.tools])].sort();
  const q = query.trim().toLowerCase();
  // A connector found by its name shows every tool; otherwise only those that match.
  const said = (tool: string) => c.descriptions?.[tool] ?? "";
  const tools = q && !c.name.toLowerCase().includes(q) ? all.filter((x) => x.toLowerCase().includes(q) || said(x).toLowerCase().includes(q)) : all;
  const shown = g.on && (open || Boolean(q));
  const named = g.text.split(",").map((x) => x.trim()).filter(Boolean).length;
  const summary = g.all ? t("everyTool") : all.length ? t("toolsOf", { on: g.tools.length, total: all.length }) : t("toolCount", { count: named });
  const tick = (tool: string, on: boolean) => setGrant({ tools: on ? [...g.tools, tool] : g.tools.filter((x) => x !== tool) });
  const row = (tool: string) => (
    <ToolCell key={tool} approval={g.tools.includes(tool) ? pick(`mcp__${c.name}__${tool}`) : null}>
      <CheckRow
        label={
          <code className={cn("text-xs break-all", said(tool) && "cursor-help underline decoration-muted-foreground/40 decoration-dotted underline-offset-2")} title={said(tool) || undefined}>
            {tool}
          </code>
        }
        checked={g.tools.includes(tool)}
        onChange={(on) => tick(tool, on)}
      />
    </ToolCell>
  );
  return (
    <div className="rounded-lg border px-3 py-2">
      <div className="flex items-center gap-2">
        <div className="min-w-0 flex-1">
          <CheckRow
            label={<span className="font-medium">{c.name}</span>}
            checked={g.on}
            onChange={(on) => {
              setGrant({ on });
              if (on) setOpen(true);
            }}
            hint={c.missing ? (admin ? t("notConfigured") : t("grantedKept")) : c.enabled ? undefined : t("switchedOff")}
          />
        </div>
        {g.on ? (
          <button
            type="button"
            className="flex shrink-0 items-center gap-1 rounded-md p-1 text-xs text-muted-foreground hover:bg-muted/50 hover:text-foreground focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
            aria-expanded={shown}
            aria-label={t(shown ? "hideTools" : "showTools", { name: c.name })}
            onClick={() => setOpen(!shown)}
          >
            <Badge variant="secondary">{summary}</Badge>
            <ChevronDown className={cn("size-4 transition-transform", !shown && "-rotate-90")} />
          </button>
        ) : null}
      </div>
      {shown ? (
        <div className="mt-2 space-y-2 pb-1 pl-6">
          {/* ai-os's own tools: an agent manager grants them one by one. */}
          {c.name === "aios" && !admin && !g.all ? null : (
            <ToolCell approval={g.all ? pick(`mcp__${c.name}__*`) : null}>
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
                <label className="flex items-center gap-2">
                  <input type="radio" checked={g.all} onChange={() => setGrant({ all: true })} /> {t("everyTool")}
                </label>
                <label className="flex items-center gap-2">
                  <input type="radio" checked={!g.all} onChange={() => setGrant({ all: false })} /> {t("onlyThese")}
                </label>
                {!g.all && tools.length > 1 && c.name !== "aios" ? (
                  <span className="flex gap-1 text-xs">
                    <button type="button" className="underline-offset-2 hover:underline" onClick={() => setGrant({ tools: [...new Set([...g.tools, ...tools])] })}>
                      {q ? t("tickShown") : t("tickAll")}
                    </button>
                    <span className="text-muted-foreground">·</span>
                    <button type="button" className="underline-offset-2 hover:underline" onClick={() => setGrant({ tools: g.tools.filter((x) => !tools.includes(x)) })}>
                      {t("tickNone")}
                    </button>
                  </span>
                ) : null}
              </div>
            </ToolCell>
          )}
          {!g.all ? (
            tools.length && c.name === "aios" ? (
              <AiosToolGroups
                tools={tools}
                selected={g.tools}
                onChange={(ts, on) => setGrant({ tools: on ? [...new Set([...g.tools, ...ts])] : g.tools.filter((x) => !ts.includes(x)) })}
                renderTool={row}
              />
            ) : tools.length ? (
              <div className="grid gap-x-8 sm:grid-cols-2">{tools.map(row)}</div>
            ) : all.length ? null : (
              <Input value={g.text} onChange={(e) => setGrant({ text: e.target.value })} placeholder={t("toolNamesPlaceholder")} />
            )
          ) : null}
          {c.settings ? <ConnectorSettings name={c.name} settings={c.settings} locked={c.locked ?? []} /> : null}
        </div>
      ) : null}
    </div>
  );
}
