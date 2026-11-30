import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Bot, ChevronRight, Plus } from "lucide-react";
import { Fragment, useState } from "react";
import { toast } from "sonner";
import { ListView } from "@/components/list-view";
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
import { Hint, Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { AudiencePicker } from "@/components/audience-picker";
import { api, type Agent, type AgentsData, type ToolApproval } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { goSaved, href } from "@/lib/router";
import { can, useMe } from "@/lib/use-me";
import { cn } from "@/lib/utils";

// Which agent may use which built-in tool, skill and connector. ai-os enforces it in
// code on every tool call; a change applies to the next turn, no restart.

const MODELS = ["", "sonnet", "opus", "haiku"];

export const useAgents = (options?: { enabled?: boolean }) =>
  useQuery({ queryKey: ["agents"], queryFn: () => api<AgentsData>("GET", "/api/agents"), ...options });

function AgentBadges({ a }: { a: Agent }) {
  return (
    <>
      {a.fixed ? <Badge variant="secondary">fixed</Badge> : null}
      {!a.enabled ? <Badge variant="destructive">off</Badge> : null}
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
        title="Agents"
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
        keyOf={(a) => a.name}
        text={(a) => `${a.name} ${a.description}`}
        facets={[
          { label: "states", value: (a) => (a.enabled ? "on" : "off"), options: ["on", "off"] },
          { label: "models", value: (a) => a.model || "default" },
          { label: "skills", value: (a) => a.skills },
          { label: "connectors", value: (a) => Object.keys(a.connectors) },
        ]}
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
    ? { name: "", description: "", prompt: "", model: null, enabled: true, builtin_tools: [], skills: [], connectors: {}, approvals: {}, fixed: false }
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
    builtin: new Set(a?.builtin_tools ?? []),
    skills: new Set(a?.skills ?? []),
    approvals: { ...(a?.approvals ?? {}) } as Record<string, ToolApproval>,
    grants: Object.fromEntries(
      connectorList.map((c) => {
        const granted = a?.connectors[c.name];
        return [c.name, { on: c.name in (a?.connectors ?? {}), all: granted === null, tools: granted ?? [], text: (granted ?? []).join(", ") }];
      }),
    ) as Record<string, Grant>,
  });
  const [form, setForm] = useState(fresh);
  // Compared as written to the file: sets and lists in any order are the same.
  const snapshot = (f: ReturnType<typeof fresh>) =>
    JSON.stringify(f, (_key, v) => (v instanceof Set ? [...v].sort() : Array.isArray(v) && v.every((x) => typeof x === "string") ? [...v].sort() : v));
  const dirty = !readOnly && snapshot(form) !== snapshot(fresh());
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
  // a global deny, then this agent's setting for the whole connector, then aios.yaml,
  // then a code connector's manifest; otherwise it runs without asking.
  const global = data.approval_tools ?? {};
  const fallback = (tool: string): Fallback => {
    const server = tool.startsWith("mcp__") ? tool.slice(5).split("__")[0] : null;
    const all = server ? `mcp__${server}__*` : null;
    const configured = global[tool] ?? (all && tool !== all ? global[all] : undefined);
    if (configured === "deny") return "deny";
    const own = all && tool !== all ? form.approvals[all] : undefined;
    if (own) return own;
    if (configured) return configured;
    const asked = server ? (data.connectors.find((c) => c.name === server)?.asked ?? []) : [];
    if (tool === all) return asked.length || Object.keys(global).some((t) => t.startsWith(`mcp__${server}__`)) ? "mixed" : "allow";
    return asked.includes(tool.slice(7 + (server?.length ?? 0))) ? "ask" : "allow";
  };
  // The granted tools, in the order of the cards above: built-in, then per connector
  // all of its tools, then each one ticked.
  const approvalRows = [
    ...builtins.filter((t) => form.builtin.has(t)),
    ...connectorList.flatMap((c) => {
      const g = form.grants[c.name];
      if (!g.on) return [];
      const ticked = g.all ? [] : c.tools && c.tools.length ? [...g.tools].sort() : g.text.split(",").map((t) => t.trim()).filter(Boolean);
      return [`mcp__${c.name}__*`, ...ticked.map((t) => `mcp__${c.name}__${t}`)];
    }),
  ];

  const save = useMutation({
    mutationFn: async () => {
      if (!a) throw new Error("no such agent");
      const connectors: Record<string, string[] | null> = {};
      for (const c of connectorList) {
        const g = form.grants[c.name];
        if (!g.on) continue;
        const pick = c.tools && c.tools.length ? g.tools : g.text.split(",").map((t) => t.trim()).filter(Boolean);
        connectors[c.name] = g.all ? null : pick;
      }
      // Only settings for what is granted; a tool not offered here keeps its setting.
      const granted = (tool: string) => {
        if (!tool.startsWith("mcp__")) return form.builtin.has(tool) || !builtins.includes(tool);
        const [server, name] = tool.slice(5).split("__");
        const g = form.grants[server];
        if (!g) return true;
        return g.on && (name === "*" || (!g.all && (g.tools.includes(name) || g.text.split(",").map((t) => t.trim()).includes(name))));
      };
      const approvals = Object.fromEntries(Object.entries(form.approvals).filter(([t]) => granted(t)));
      const body = {
        description: form.description.trim(),
        prompt: form.prompt,
        model: form.model || null,
        enabled: a.fixed || form.enabled,
        // Task is not offered outside the orchestrator, so keep whatever was there.
        builtin_tools: [...form.builtin].filter((t) => builtins.includes(t)).concat(a.builtin_tools.filter((t) => !builtins.includes(t))),
        skills: [...form.skills],
        connectors,
        approvals,
        available_to: form.available && form.available.length ? form.available : null,
      };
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
                    approvals: a.approvals ?? {},
                    available_to: a.available_to ?? null,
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
              Description
              <Textarea rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
              <Hint>How the orchestrator decides when to delegate to it.</Hint>
            </Label>
            <div className="flex flex-wrap items-end gap-4">
              <Label className="w-44">
                Model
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
              </label>
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Built-in tools</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-x-4 sm:grid-cols-3">
            {builtins.map((t) => (
              <CheckRow key={t} label={t} checked={form.builtin.has(t)} onChange={(on) => setForm({ ...form, builtin: toggle(form.builtin, t, on) })} />
            ))}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Skills</CardTitle>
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
            <CardTitle>Connectors</CardTitle>
            <CardDescription>Every tool, or only the ones ticked.</CardDescription>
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
                      <div className="flex gap-4 text-sm">
                        <label className="flex items-center gap-2">
                          <input type="radio" checked={g.all} onChange={() => setGrant(c.name, { all: true })} /> every tool
                        </label>
                        <label className="flex items-center gap-2">
                          <input type="radio" checked={!g.all} onChange={() => setGrant(c.name, { all: false })} /> only these
                        </label>
                      </div>
                      {!g.all ? (
                        tools.length ? (
                          <div className="grid gap-x-4 sm:grid-cols-2">
                            {tools.map((t) => (
                              <CheckRow
                                key={t}
                                label={<code className="text-xs">{t}</code>}
                                checked={g.tools.includes(t)}
                                onChange={(on) => setGrant(c.name, { tools: on ? [...g.tools, t] : g.tools.filter((x) => x !== t) })}
                              />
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
        <Card>
          <CardHeader>
            <CardTitle>Approvals</CardTitle>
            <CardDescription>
              Whether a call of a granted tool asks a person first. Default follows Settings → Approvals; a tool marked "by rule" may be asked by ai-os&apos;s own rule anyway.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {approvalRows.length ? (
              <div className="divide-y">
                {approvalRows.map((tool) => (
                  <ApprovalRow key={tool} tool={tool} value={form.approvals[tool]} fallback={fallback(tool)} onChange={(v) => setApproval(tool, v)} />
                ))}
              </div>
            ) : (
              <span className="text-sm text-muted-foreground">No tools granted.</span>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Available to</CardTitle>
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
        <Card>
          <CardHeader>
            <CardTitle>Prompt</CardTitle>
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

const SAYS: Record<Fallback, string> = { ask: "asks", allow: "no ask", deny: "denied", mixed: "per tool" };
const CHOICES: { value: ToolApproval | ""; label: string }[] = [
  { value: "", label: "Default" },
  { value: "ask", label: "Ask" },
  { value: "allow", label: "No ask" },
];

/** One granted tool (or all of a connector's) and whether its calls ask a person
 * first: as Settings → Approvals says (Default, with what that is), always, or
 * never. A tool denied there for every agent says so instead. */
function ApprovalRow({ tool, value, fallback, onChange }: { tool: string; value: ToolApproval | undefined; fallback: Fallback; onChange: (v: ToolApproval | "") => void }) {
  const [server, name] = tool.startsWith("mcp__") ? tool.slice(5).split("__") : [null, tool];
  const ruled = RULED.has(tool) && (value ?? fallback) === "allow";
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 py-1.5">
      <div className="min-w-0 flex-1 text-sm">
        {server ? <span className="text-muted-foreground">{server} · </span> : null}
        {name === "*" ? <span className="font-medium">all its tools</span> : <code className="text-xs">{name}</code>}
        <span className="ml-2 text-xs text-muted-foreground">
          {fallback === "deny" ? null : `default: ${SAYS[fallback]}`}
          {ruled ? " · by rule" : ""}
        </span>
      </div>
      {fallback === "deny" ? (
        <Badge variant="destructive" title="Denied under Settings → Approvals, for every agent">
          denied for all agents
        </Badge>
      ) : (
        <div role="radiogroup" aria-label={`Approval for ${tool}`} className="inline-flex shrink-0 rounded-md border p-0.5">
          {CHOICES.map((c) => (
            <button
              key={c.value}
              type="button"
              role="radio"
              aria-checked={(value ?? "") === c.value}
              onClick={() => onChange(c.value)}
              className={cn(
                "rounded px-2.5 py-0.5 text-xs transition-colors",
                (value ?? "") === c.value ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:text-foreground",
              )}
            >
              {c.label}
            </button>
          ))}
        </div>
      )}
    </div>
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
