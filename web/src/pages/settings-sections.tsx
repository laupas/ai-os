import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, CheckCircle2, Download, Loader2, PlugZap, Plus, RefreshCw, Save, Trash2, X, XCircle } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import { toast } from "sonner";
import { AI_NOTICE } from "@/components/ai-notice";
import { ErrorBox, Loading } from "@/components/page";
import { SettingsFields, type Schema, type Values } from "@/components/schema-form";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { CheckRow } from "@/components/ui/checkbox";
import { Hint, Input, Label, NativeSelect } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { api, type AgentsData, type SettingsSections, type ToolApproval } from "@/lib/api";
import { useUnsaved } from "@/lib/router";
import { cn } from "@/lib/utils";

// The aios.yaml sections the forms edit, one PUT per section. What is not set
// stays out of the file, so its default applies; each save is a commit and
// applies at once. Approvals and Data access are two views of `permissions`: each
// saves its own keys and keeps the other's.

type Section = SettingsSections["sections"][string];

const isPlain = (v: unknown): v is Values => typeof v === "object" && v !== null && !Array.isArray(v);

function useSections() {
  return useQuery({ queryKey: ["settings-sections"], queryFn: () => api<SettingsSections>("GET", "/api/settings/sections") });
}

/** The section's schema with only `keys` in it, for a form that shows part of it. */
function only(schema: Schema, keys: string[]): Schema {
  const target = schema.$ref ? schema.$defs[String(schema.$ref).split("/").pop()!] : schema;
  return { ...target, $defs: schema.$defs, properties: Object.fromEntries(keys.map((k) => [k, target.properties[k]])) };
}

/** Saves the sections that changed, in order; true when all went through. */
function useSave() {
  const queryClient = useQueryClient();
  return async (changes: Record<string, unknown>) => {
    try {
      for (const [key, value] of Object.entries(changes)) {
        await api("PUT", `/api/settings/sections/${key}`, { value: value ?? null });
      }
      void queryClient.invalidateQueries({ queryKey: ["settings-sections"] });
      void queryClient.invalidateQueries({ queryKey: ["settings"] });
      void queryClient.invalidateQueries({ queryKey: ["restart-needed"] });
      toast.success("Saved and committed. Restart ai-os to apply it.");
      return true;
    } catch (e) {
      toast.error((e as Error).message);
      return false;
    }
  };
}

function SectionCard({ title, description, dirty, onSave, children }: { title: string; description: ReactNode; dirty: boolean; onSave: () => void; children: ReactNode }) {
  useUnsaved(dirty);
  return (
    <Card className="max-w-3xl">
      <CardHeader className="flex-row items-start gap-3">
        <div className="flex-1">
          <CardTitle>{title}</CardTitle>
          <CardDescription>{description}</CardDescription>
        </div>
        <Button onClick={onSave} disabled={!dirty}>
          <Save /> Save
        </Button>
      </CardHeader>
      <CardContent className="space-y-5">{children}</CardContent>
    </Card>
  );
}

function Loaded({ children }: { children: (sections: Record<string, Section>) => ReactNode }) {
  const { data, isLoading, error } = useSections();
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  return <>{children(data.sections)}</>;
}

/** Seconds stored, shown in a friendlier unit. */
function DurationField({ label, hint, seconds, fallback, unit, onChange }: { label: string; hint: string; seconds: number | undefined; fallback: number; unit: "minutes" | "hours"; onChange: (s: number | undefined) => void }) {
  const factor = unit === "minutes" ? 60 : 3600;
  const shown = (s: number) => String(Math.round((s / factor) * 100) / 100);
  return (
    <Label>
      {label}
      <span className="flex items-center gap-2">
        <Input
          type="number"
          min={0}
          step="any"
          className="w-32"
          placeholder={shown(fallback)}
          value={seconds === undefined ? "" : shown(seconds)}
          onChange={(e) => onChange(e.target.value === "" ? undefined : Math.round(Number(e.target.value) * factor))}
        />
        <span className="text-sm font-normal text-muted-foreground">{unit}</span>
      </span>
      <Hint>{hint}</Hint>
    </Label>
  );
}

// ─── General ────────────────────────────────────────────────────────────────

export function GeneralPanel() {
  return (
    <div className="space-y-3">
      <Loaded>{(s) => <GeneralForm key={JSON.stringify([s.timezone.value, s.triggers.value])} timezone={s.timezone} triggers={s.triggers} />}</Loaded>
      <Loaded>{(s) => <RateLimitsCard key={JSON.stringify(s.rate_limits.value)} section={s.rate_limits} />}</Loaded>
      <Loaded>{(s) => <AiNoticeCard key={JSON.stringify(s.ai_notice.value)} section={s.ai_notice} />}</Loaded>
      <Loaded>{(s) => <ApiDocsCard section={s.api_docs} />}</Loaded>
    </div>
  );
}

function GeneralForm({ timezone, triggers }: { timezone: Section; triggers: Section }) {
  const [zone, setZone] = useState((timezone.value as string | null) ?? "");
  const [trig, setTrig] = useState<Values>(isPlain(triggers.value) ? triggers.value : {});
  const save = useSave();
  const zones = useMemo(() => {
    try {
      return Intl.supportedValuesOf("timeZone");
    } catch {
      return [];
    }
  }, []);
  const effective = zone || (timezone.schema.default as string);
  let now = "";
  try {
    now = new Date().toLocaleString(undefined, { timeZone: effective, weekday: "short", hour: "2-digit", minute: "2-digit" });
  } catch {
    now = "";
  }
  const zoneDirty = zone !== ((timezone.value as string | null) ?? "");
  const trigDirty = JSON.stringify(trig) !== JSON.stringify(isPlain(triggers.value) ? triggers.value : {});
  const onSave = () => {
    const changes: Record<string, unknown> = {};
    if (zoneDirty) changes.timezone = zone || null;
    if (trigDirty) changes.triggers = Object.keys(trig).length ? trig : null;
    void save(changes);
  };
  return (
    <SectionCard title="General" description="Time zone and the triggers. Applies at once." dirty={zoneDirty || trigDirty} onSave={onSave}>
      <Label>
        Time zone
        <Input list="aios-timezones" className="max-w-sm" placeholder={timezone.schema.default} value={zone} onChange={(e) => setZone(e.target.value.trim())} />
        <datalist id="aios-timezones">
          {zones.map((z) => (
            <option key={z} value={z} />
          ))}
        </datalist>
        <Hint>
          For triggers and the dates agents see. {now ? `Now there: ${now}.` : "Not a time zone this browser knows."}
        </Hint>
      </Label>
      <div className="space-y-2">
        <div className="text-sm font-medium">Triggers</div>
        <SettingsFields schema={only(triggers.schema, ["enabled", "tick_seconds"])} values={trig} onChange={setTrig} />
      </div>
    </SectionCard>
  );
}

const LIMITS: { key: string; label: string; hint: string }[] = [
  { key: "messages_per_minute", label: "Messages a minute", hint: "Per person: messages, voice notes and trigger runs, what costs tokens. A group can set its own under Groups." },
  { key: "reads_per_minute", label: "Reads a minute", hint: "Per person: everything else that only reads." },
  { key: "writes_per_minute", label: "Changes a minute", hint: "Per person: everything else that changes something." },
  { key: "login_per_minute", label: "Sign-in requests a minute", hint: "Per address, before signing in: the login page, single sign-on, OAuth returns." },
  { key: "hooks_per_minute", label: "Webhook calls a minute", hint: "Per address: trigger webhooks." },
  { key: "hook_failures", label: "Wrong webhook tokens before blocking", hint: "Per address." },
  { key: "hook_block_minutes", label: "Block for (minutes)", hint: "How long an address that kept sending wrong tokens is refused." },
];

/** How often the console answers before "too many requests" (429). Applies at once. */
function RateLimitsCard({ section }: { section: Section }) {
  const queryClient = useQueryClient();
  const initial: Values = isPlain(section.value) ? section.value : {};
  const [values, setValues] = useState<Values>(initial);
  const target = section.schema.$ref ? section.schema.$defs[String(section.schema.$ref).split("/").pop()!] : section.schema;
  const defaults = (key: string) => String(target.properties?.[key]?.default ?? "");
  const enabled = values.enabled !== false;
  const dirty = JSON.stringify(values) !== JSON.stringify(initial);
  const save = async () => {
    try {
      const clean = Object.fromEntries(Object.entries(values).filter(([, v]) => v !== undefined && v !== ""));
      await api("PUT", "/api/settings/sections/rate_limits", { value: Object.keys(clean).length ? clean : null });
      await queryClient.invalidateQueries({ queryKey: ["settings-sections"] });
      toast.success("Rate limits saved. They apply at once.");
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  return (
    <SectionCard
      title="Rate limits"
      description="Who asks too often gets 'too many requests' (429) until the minute has passed. Counted per person after signing in, per address before. Applies at once."
      dirty={dirty}
      onSave={() => void save()}
    >
      <label className="flex items-center gap-3 text-sm font-medium">
        <Switch checked={enabled} onCheckedChange={(on) => setValues((v) => ({ ...v, enabled: on ? undefined : false }))} /> Limit requests
      </label>
      {enabled ? (
        <div className="grid gap-4 sm:grid-cols-2">
          {LIMITS.map((l) => (
            <Label key={l.key}>
              {l.label}
              <Input
                type="number"
                min={1}
                className="w-32"
                placeholder={defaults(l.key)}
                value={values[l.key] === undefined ? "" : String(values[l.key])}
                onChange={(e) => setValues((v) => ({ ...v, [l.key]: e.target.value === "" ? undefined : Number(e.target.value) }))}
              />
              <Hint>{l.hint}</Hint>
            </Label>
          ))}
        </div>
      ) : null}
    </SectionCard>
  );
}

/** How ai-os says that text comes from an AI (EU AI Act, Art. 50): the line below
 * every message an agent sends, and the notice below the console's chat box. Unset
 * keeps the defaults; off stores an empty footer or `chat_notice: false`. Applies at once. */
function AiNoticeCard({ section }: { section: Section }) {
  const queryClient = useQueryClient();
  const target = section.schema.$ref ? section.schema.$defs[String(section.schema.$ref).split("/").pop()!] : section.schema;
  const fallback = String(target.properties?.message_footer?.default ?? "");
  const chatFallback = String(target.properties?.chat_text?.default ?? AI_NOTICE);
  const value: Values = isPlain(section.value) ? section.value : {};
  const stored = typeof value.message_footer === "string" ? value.message_footer : undefined;
  const storedChat = typeof value.chat_text === "string" ? value.chat_text.trim() : "";
  const initial = { on: stored === undefined || stored.trim() !== "", text: stored?.trim() ? stored : "", chat: value.chat_notice !== false, chatText: storedChat };
  const [on, setOn] = useState(initial.on);
  const [text, setText] = useState(initial.text);
  const [chat, setChat] = useState(initial.chat);
  const [chatText, setChatText] = useState(initial.chatText);
  const dirty = on !== initial.on || chat !== initial.chat || (on && text !== initial.text) || (chat && chatText !== initial.chatText);
  const save = async () => {
    const next: Values = {};
    if (!on) next.message_footer = "";
    else if (text.trim() && text.trim() !== fallback) next.message_footer = text.trim();
    if (!chat) next.chat_notice = false;
    else if (chatText.trim() && chatText.trim() !== chatFallback) next.chat_text = chatText.trim();
    try {
      await api("PUT", "/api/settings/sections/ai_notice", { value: Object.keys(next).length ? next : null });
      await queryClient.invalidateQueries({ queryKey: ["settings-sections"] });
      await queryClient.invalidateQueries({ queryKey: ["me"] });
      toast.success("AI notice saved. It applies at once.");
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const preview = (text.trim() || fallback).replaceAll("{user}", "Alice");
  return (
    <SectionCard
      title="AI notice"
      description="How people are told that a text comes from an AI, as the EU AI Act asks. Embedded chats always say so themselves. Applies at once."
      dirty={dirty}
      onSave={() => void save()}
    >
      <label className="flex items-center gap-3 text-sm font-medium">
        <Switch checked={chat} onCheckedChange={setChat} /> Show the notice below the console's chat box
      </label>
      {chat ? (
        <Label>
          Notice
          <Input placeholder={chatFallback} value={chatText} onChange={(e) => setChatText(e.target.value)} />
          <Hint>Shown below the chat box to everyone who chats in the console. Empty keeps the default.</Hint>
        </Label>
      ) : (
        <Hint>Off: the console's chat shows no notice. Embedded chats still do.</Hint>
      )}
      <label className="flex items-center gap-3 text-sm font-medium">
        <Switch checked={on} onCheckedChange={setOn} /> Add a footer to messages agents send (Signal, mail, Teams, Slack)
      </label>
      {on ? (
        <Label>
          Footer
          <Input placeholder={fallback} value={text} onChange={(e) => setText(e.target.value)} />
          <Hint>
            <code>{"{user}"}</code> is the person the agent works for. Empty keeps the default. Example: <em>{preview}</em>
          </Hint>
        </Label>
      ) : (
        <Hint>Off: recipients are not told. Only where every one of them knows anyway.</Hint>
      )}
    </SectionCard>
  );
}

/** One switch: the API's OpenAPI description and a Swagger page, for administrators. Applies at once. */
function ApiDocsCard({ section }: { section: Section }) {
  const queryClient = useQueryClient();
  const [busy, setBusy] = useState(false);
  const on = isPlain(section.value) && section.value.enabled === true;
  const toggle = async (enabled: boolean) => {
    setBusy(true);
    try {
      await api("PUT", "/api/settings/sections/api_docs", { value: enabled ? { enabled: true } : null });
      await queryClient.invalidateQueries({ queryKey: ["settings-sections"] });
      toast.success(enabled ? "API docs are on." : "API docs are off.");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card className="max-w-3xl">
      <CardHeader className="flex-row items-start gap-3">
        <div className="flex-1">
          <CardTitle>API docs</CardTitle>
          <CardDescription>
            Every route of the console's API, with a Swagger page to read and try them (OpenAPI 3.1). Only administrators see it. Applies at once.
          </CardDescription>
        </div>
        <Switch checked={on} disabled={busy} onCheckedChange={(v) => void toggle(v)} aria-label="API docs" />
      </CardHeader>
      {on ? (
        <CardContent className="flex flex-wrap gap-2">
          <Button asChild variant="outline" size="sm">
            <a href="/api/docs" target="_blank" rel="noreferrer">
              <BookOpen /> Open the API docs
            </a>
          </Button>
          <Button asChild variant="ghost" size="sm">
            <a href="/api/openapi.json" target="_blank" rel="noreferrer">
              openapi.json
            </a>
          </Button>
        </CardContent>
      ) : null}
    </Card>
  );
}

// ─── Agents ─────────────────────────────────────────────────────────────────

const MODELS = [
  { value: "", label: "Claude Code default" },
  { value: "opus", label: "Opus: most capable" },
  { value: "sonnet", label: "Sonnet: balanced" },
  { value: "haiku", label: "Haiku: fastest, cheapest" },
];

/** Built-in Claude Code tools that may be offered. Never Bash: the process
 * environment holds every secret, and the server refuses it too. */
const BUILTIN_TOOLS: [string, string][] = [
  ["Task", "hand work to another agent"],
  ["Skill", "use the skills it was given"],
  ["TodoWrite", "keep a to-do list during a turn"],
  ["WebSearch", "search the web"],
  ["WebFetch", "read a web page"],
  ["Read", "read files"],
  ["Grep", "search in files"],
  ["Glob", "find files by name"],
  ["Edit", "change files"],
  ["Write", "write files"],
];
// Only tools FileAccessRule checks; NotebookEdit is not one, so it is not offered.
const FILE_TOOLS = new Set(["Read", "Grep", "Glob", "Edit", "Write"]);

export function AgentsSettingsPanel() {
  return <Loaded>{(s) => <AgentsForm key={JSON.stringify(s.agent.value)} section={s.agent} />}</Loaded>;
}

function AgentsForm({ section }: { section: Section }) {
  // Everything set is kept, `auth` too: the Claude tab owns that one.
  const initial = isPlain(section.value) ? section.value : {};
  const [values, setValues] = useState<Values>(initial);
  const save = useSave();
  const schema = section.schema.$ref ? section.schema.$defs[String(section.schema.$ref).split("/").pop()!] : section.schema;
  const defaults: string[] = schema.properties.builtin_tools.default;
  const tools = (values.builtin_tools as string[] | undefined) ?? defaults;
  const model = (values.model as string | undefined) ?? "";
  const custom = model !== "" && !MODELS.some((m) => m.value === model);
  const set = (key: string, value: unknown) =>
    setValues((v) => {
      const next = { ...v };
      if (value === undefined) delete next[key];
      else next[key] = value;
      return next;
    });
  const toggle = (tool: string, on: boolean) => {
    const next = on ? [...tools, tool] : tools.filter((t) => t !== tool);
    const ordered = BUILTIN_TOOLS.map(([t]) => t).filter((t) => next.includes(t));
    const extra = next.filter((t) => !ordered.includes(t));
    const all = [...ordered, ...extra];
    set("builtin_tools", JSON.stringify([...all].sort()) === JSON.stringify([...defaults].sort()) ? undefined : all);
  };
  const dirty = JSON.stringify(values) !== JSON.stringify(initial);
  const offered = [...BUILTIN_TOOLS, ...tools.filter((t) => !BUILTIN_TOOLS.some(([b]) => b === t)).map((t): [string, string] => [t, ""])];
  return (
    <SectionCard
      title="Agents"
      description="What applies to every agent: the model when an agent names none, the built-in tools any agent may be given, and how long a turn may run. Applies from the next turn."
      dirty={dirty}
      onSave={() => void save({ agent: Object.keys(values).length ? values : null })}
    >
      <Label>
        Default model
        <span className="flex flex-wrap gap-2">
          <NativeSelect className="w-auto min-w-56" value={custom ? "custom" : model} onChange={(e) => set("model", e.target.value === "custom" ? "claude-" : e.target.value || undefined)}>
            {MODELS.map((m) => (
              <option key={m.value} value={m.value}>
                {m.label}
              </option>
            ))}
            <option value="custom">Another model id…</option>
          </NativeSelect>
          {custom ? <Input className="w-64 font-mono" value={model} onChange={(e) => set("model", e.target.value.trim() || undefined)} /> : null}
        </span>
        <Hint>Used by agents that do not set their own model on the Agents page.</Hint>
      </Label>

      <div className="space-y-2">
        <div className="text-sm font-medium">Built-in tools agents may be given</div>
        <Hint>
          The most any agent can get; each agent is then given some of these on the Agents page. Bash is never offered: the process
          environment holds the secrets. The file tools only reach the folders under <code>files</code> in aios.yaml.
        </Hint>
        <div className="grid gap-x-6 gap-y-1 sm:grid-cols-2">
          {offered.map(([tool, what]) => (
            <CheckRow
              key={tool}
              checked={tools.includes(tool)}
              onChange={(on) => toggle(tool, on)}
              label={
                <span>
                  <code className="text-xs">{tool}</code>
                  {what ? <span className="text-muted-foreground"> · {what}</span> : null}
                  {FILE_TOOLS.has(tool) ? <Badge variant="outline" className="ml-1.5">files</Badge> : null}
                </span>
              }
            />
          ))}
        </div>
        {values.builtin_tools === undefined ? <Hint>The default set.</Hint> : null}
      </div>

      <DurationField
        label="Turn time limit"
        hint="A turn still running after this long is stopped. Time spent waiting for an approval does not count."
        seconds={values.turn_timeout_seconds as number | undefined}
        fallback={schema.properties.turn_timeout_seconds.default}
        unit="minutes"
        onChange={(s) => set("turn_timeout_seconds", s)}
      />
      <DurationField
        label="Wait for a busy runner"
        hint="How long a turn for an agent on a runner waits while every fitting runner is busy. A runner that is not connected is not waited for."
        seconds={values.runner_wait_seconds as number | undefined}
        fallback={schema.properties.runner_wait_seconds.default}
        unit="minutes"
        onChange={(s) => set("runner_wait_seconds", s)}
      />
    </SectionCard>
  );
}

// ─── ai-os's own turns (shown on Runners) ──────────────────────────────────

const SERVER_FIELDS: [string, string, number, string][] = [
  ["max_parallel_turns", "Turns at once", 1, "Each turn starts a Claude CLI on this server, which takes memory. More wait for a slot: chats first, then workflow steps, then triggers. Turns on a runner do not count."],
  ["max_queued_turns", "Turns that may wait", 0, "Beyond this a new turn is refused and a webhook answers 503."],
  ["overflow_after_seconds", "Overflow after (seconds)", 0, "How long a turn waits for its place (a slot here, or the runner of its conversation's last turn) before it goes to a runner that takes overflow, or to the first free slot here."],
];

/** How many turns ai-os runs itself, and when they overflow: three keys of the
 * `agent` section, saved with the rest of it untouched. Applies from the next turn. */
export function ServerTurnsForm({ onDone }: { onDone: () => void }) {
  return <Loaded>{(s) => <ServerTurnsFields section={s.agent} onDone={onDone} />}</Loaded>;
}

function ServerTurnsFields({ section, onDone }: { section: Section; onDone: () => void }) {
  const queryClient = useQueryClient();
  const initial = isPlain(section.value) ? section.value : {};
  const [values, setValues] = useState<Values>(initial);
  const [busy, setBusy] = useState(false);
  const schema = section.schema.$ref ? section.schema.$defs[String(section.schema.$ref).split("/").pop()!] : section.schema;
  const set = (key: string, value: number | undefined) =>
    setValues((v) => {
      const next = { ...v };
      if (value === undefined) delete next[key];
      else next[key] = value;
      return next;
    });
  const save = async () => {
    setBusy(true);
    try {
      await api("PUT", "/api/settings/sections/agent", { value: Object.keys(values).length ? values : null });
      void queryClient.invalidateQueries({ queryKey: ["settings-sections"] });
      void queryClient.invalidateQueries({ queryKey: ["settings"] });
      toast.success("Saved and committed. Applies from the next turn.");
      onDone();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <form
      className="space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      {SERVER_FIELDS.map(([key, label, min, hint]) => (
        <Label key={key}>
          {label}
          <Input
            type="number"
            min={min}
            step="any"
            className="w-32"
            placeholder={String(schema.properties[key]?.default ?? "")}
            value={values[key] === undefined ? "" : String(values[key])}
            onChange={(e) => set(key, e.target.value === "" ? undefined : Number(e.target.value))}
          />
          <Hint>{hint}</Hint>
        </Label>
      ))}
      <Button type="submit" disabled={busy || JSON.stringify(values) === JSON.stringify(initial)}>
        <Save /> Save
      </Button>
    </form>
  );
}

// ─── Approvals ──────────────────────────────────────────────────────────────

export function PermissionsPanel() {
  const agents = useQuery({ queryKey: ["agents"], queryFn: () => api<AgentsData>("GET", "/api/agents") });
  const sections = useSections();
  // Every tool name ai-os knows: a connector's are known once it has run, here or in a turn.
  const known = useMemo(() => {
    const names = new Set<string>();
    for (const c of agents.data?.connectors ?? []) for (const t of c.tools ?? []) names.add(`mcp__${c.name}__${t}`);
    return names;
  }, [agents.data]);
  const connectors = agents.data?.connectors.map((c) => c.name) ?? [];
  if (sections.isLoading) return <Loading />;
  if (sections.error || !sections.data) return <ErrorBox error={sections.error} />;
  const s = sections.data.sections;
  return (
    <div className="space-y-3">
      <ToolLookup data={agents.data} />
      <PermissionsForm
        key={JSON.stringify([s.approval.value, s.permissions.value])}
        approval={s.approval}
        permissions={s.permissions}
        defaults={sections.data.collections ?? {}}
        known={known}
        connectors={connectors}
      />
    </div>
  );
}

/** Starts the connectors whose tools are not known yet (or all of them, to refresh),
 * the way the Connectors page's Start does, so their tools can be picked below. */
function ToolLookup({ data }: { data: AgentsData | undefined }) {
  const queryClient = useQueryClient();
  const [running, setRunning] = useState<string[]>([]);
  const enabled = (data?.connectors ?? []).filter((c) => c.enabled && c.name !== "aios");
  const unknown = enabled.filter((c) => !c.tools?.length);
  const targets = unknown.length ? unknown : enabled;
  if (!enabled.length) return null;
  const look = async () => {
    setRunning(targets.map((c) => c.name));
    const results = await Promise.allSettled(
      targets.map(async (c) => {
        try {
          const r = await api<{ status: string; error: string | null }>("POST", `/api/connectors/${encodeURIComponent(c.name)}/start`);
          if (r.status !== "connected") throw new Error(`${c.name}: ${r.error ?? r.status}`);
        } finally {
          setRunning((left) => left.filter((n) => n !== c.name));
        }
      }),
    );
    void queryClient.invalidateQueries({ queryKey: ["agents"] });
    const failed = results.flatMap((r) => (r.status === "rejected" ? [(r.reason as Error).message] : []));
    if (failed.length) toast.error(`Not started: ${failed.join("; ")}`);
    else toast.success("Tools looked up.");
  };
  return (
    <Card className="flex max-w-3xl flex-wrap items-center gap-3 p-4">
      <p className="min-w-0 flex-1 text-sm text-muted-foreground">
        {running.length
          ? `Starting ${running.join(", ")}…`
          : unknown.length
            ? `The tools of ${unknown.map((c) => c.name).join(", ")} are not known yet: a connector's tools are learnt when it runs.`
            : "Every connector's tools are known."}
      </p>
      <Button variant="outline" onClick={look} disabled={running.length > 0}>
        {running.length ? <Loader2 className="animate-spin" /> : <RefreshCw />} {unknown.length ? "Look up tools" : "Refresh tools"}
      </Button>
    </Card>
  );
}

/** The former `approval.tools`, `always` and `deny`, read the way AppConfig reads
 * them into `permissions`. A save moves them there. */
function toolSettings(value: Values): Record<string, ToolApproval> {
  const list = (key: string) => (Array.isArray(value[key]) ? (value[key] as string[]) : []);
  return {
    ...Object.fromEntries(list("always").map((t) => [t, "ask" as const])),
    ...Object.fromEntries(list("deny").map((t) => [t, "deny" as const])),
    ...(isPlain(value.tools) ? (value.tools as Record<string, ToolApproval>) : {}),
  };
}

/** `permissions` as written, split into tools and collections (`data:…`). */
function permissionsOf(section: Section): { tools: Record<string, ToolApproval>; data: Record<string, string> } {
  const all = (isPlain(section.value) ? section.value : {}) as Record<string, string>;
  const pick = (data: boolean) => Object.fromEntries(Object.entries(all).filter(([k]) => k.startsWith("data:") === data));
  return { tools: pick(false) as Record<string, ToolApproval>, data: pick(true) };
}

const orNull = (v: Record<string, unknown>) => (Object.keys(v).length ? v : null);

/** The global `permissions` (tools and collections) and how long an approval
 * waits, saved together. Every agent gets these unless its own page says otherwise. */
function PermissionsForm({
  approval,
  permissions,
  defaults,
  known,
  connectors,
}: {
  approval: Section;
  permissions: Section;
  defaults: Record<string, string>;
  known: Set<string>;
  connectors: string[];
}) {
  const raw = isPlain(approval.value) ? approval.value : {};
  const current = permissionsOf(permissions);
  const initial = {
    timeout: raw.timeout_seconds as number | undefined,
    tools: { ...toolSettings(raw), ...current.tools } as Record<string, ToolApproval>,
    // By collection name; `*` for all of them.
    data: Object.fromEntries(Object.entries(current.data).map(([k, v]) => [k.slice(5), v])) as Record<string, string>,
  };
  const [values, setValues] = useState(initial);
  const save = useSave();
  const schema = approval.schema.$ref ? approval.schema.$defs[String(approval.schema.$ref).split("/").pop()!] : approval.schema;
  const migrated = "always" in raw || "deny" in raw || "tools" in raw;
  const dirty = migrated || JSON.stringify(values) !== JSON.stringify(initial);
  const body = () => ({
    permissions: orNull({ ...values.tools, ...Object.fromEntries(Object.entries(values.data).map(([k, v]) => [`data:${k}`, v])) }),
    // `approval` keeps only the timeout.
    approval: values.timeout !== undefined ? { timeout_seconds: values.timeout } : null,
  });
  return (
    <SectionCard
      title="Permissions"
      description={
        <>
          What every agent may do, unless its own page says otherwise. Never allow and No access here hold for every agent; without the administer right, an agent can only get less. Applies at once.
        </>
      }
      dirty={dirty}
      onSave={() => void save(body())}
    >
      {migrated ? <Hint>Partly written the former way, under approval; Save moves it to permissions.</Hint> : null}
      <ToolSettings value={values.tools} known={known} connectors={connectors} onChange={(tools) => setValues((v) => ({ ...v, tools }))} />
      <DataSettings value={values.data} defaults={defaults} onChange={(data) => setValues((v) => ({ ...v, data }))} />
      <DurationField
        label="Answer within"
        hint="An approval nobody answers is taken as No after this long."
        seconds={values.timeout}
        fallback={schema.properties.timeout_seconds.default}
        unit="hours"
        onChange={(timeout) => setValues((v) => ({ ...v, timeout }))}
      />
    </SectionCard>
  );
}

const APPROVAL_LABEL: Record<ToolApproval, string> = { ask: "ask", allow: "no approval", deny: "never allow" };

/** One setting per tool (or `mcp__<connector>__*` for all of a connector's). A tool
 * left out runs without asking, unless a code connector's manifest asks for it. */
function ToolSettings({
  value,
  known,
  connectors,
  onChange,
}: {
  value: Record<string, ToolApproval>;
  known: Set<string>;
  connectors: string[];
  onChange: (v: Record<string, ToolApproval>) => void;
}) {
  const [draft, setDraft] = useState("");
  const [choice, setChoice] = useState<ToolApproval>("ask");
  const add = () => {
    const name = draft.trim();
    if (!name) return;
    onChange({ ...value, [name]: choice });
    setDraft("");
  };
  // A tool of a connector that no longer exists, or not seen yet: still kept, but said.
  const state = (name: string) => {
    if (known.has(name)) return null;
    const server = name.startsWith("mcp__") ? name.slice(5).split("__")[0] : null;
    if (server && !connectors.includes(server)) return "no such connector";
    if (name.endsWith("__*")) return null;
    return "not seen yet";
  };
  const names = Object.keys(value).sort();
  const offered = [...known, ...connectors.map((c) => `mcp__${c}__*`)].filter((t) => !(t in value)).sort();
  return (
    <div className="space-y-2">
      <div className="text-sm font-medium">Tools</div>
      <Hint>Ask: a person with the approve right is asked in Slack, Teams or the console before each call.</Hint>
      {names.length === 0 ? <div className="text-sm text-muted-foreground">none: every tool runs without asking</div> : null}
      <div className="divide-y rounded-md border">
        {names.map((name) => (
          <div key={name} className="flex flex-wrap items-center gap-2 px-2 py-1.5">
            <code className="min-w-0 flex-1 truncate text-xs">{name}</code>
            {state(name) ? <Badge variant="warning">{state(name)}</Badge> : null}
            <NativeSelect
              aria-label={`Approval for ${name}`}
              className={cn("h-7 w-36 text-xs pointer-coarse:h-9", value[name] === "deny" && "border-destructive", value[name] === "allow" && "border-warning")}
              value={value[name]}
              onChange={(e) => onChange({ ...value, [name]: e.target.value as ToolApproval })}
            >
              {(Object.keys(APPROVAL_LABEL) as ToolApproval[]).map((k) => (
                <option key={k} value={k}>
                  {APPROVAL_LABEL[k]}
                </option>
              ))}
            </NativeSelect>
            <button
              type="button"
              className="rounded p-0.5 text-muted-foreground hover:text-foreground"
              onClick={() => onChange(Object.fromEntries(Object.entries(value).filter(([k]) => k !== name)))}
              aria-label={`Remove ${name}`}
            >
              <X className="size-3.5" />
            </button>
          </div>
        ))}
      </div>
      <form
        className="flex max-w-2xl flex-wrap gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          add();
        }}
      >
        <Input list="approval-tools" className="min-w-0 flex-1 font-mono text-xs md:text-xs" placeholder="mcp__connector__tool, or mcp__connector__*" value={draft} onChange={(e) => setDraft(e.target.value)} />
        <datalist id="approval-tools">
          {offered.map((t) => (
            <option key={t} value={t} />
          ))}
        </datalist>
        <NativeSelect aria-label="Approval" className="w-36" value={choice} onChange={(e) => setChoice(e.target.value as ToolApproval)}>
          {(Object.keys(APPROVAL_LABEL) as ToolApproval[]).map((k) => (
            <option key={k} value={k}>
              {APPROVAL_LABEL[k]}
            </option>
          ))}
        </NativeSelect>
        <Button type="submit" variant="outline" disabled={!draft.trim()}>
          <Plus /> Add
        </Button>
      </form>
    </div>
  );
}

// ─── Voice ──────────────────────────────────────────────────────────────────

interface VoiceField {
  variable: string;
  secret: boolean;
  source: "variable" | "environment" | null;
  value: string | null;
}
interface VoiceModel {
  name: string;
  size_mb: number;
  note: string;
  state: "missing" | "downloading" | "ready" | "failed";
  downloaded_mb: number;
  error: string | null;
}
interface VoiceState {
  provider: "local" | "openai" | "azure";
  available: boolean;
  local_model: string;
  fields: VoiceField[];
  models: VoiceModel[];
}

const PROVIDERS: Record<VoiceState["provider"], string> = {
  local: "Local, inside ai-os",
  openai: "OpenAI",
  azure: "Azure OpenAI",
};

export function VoicePanel() {
  const queryClient = useQueryClient();
  const { data } = useQuery({
    queryKey: ["settings-voice"],
    queryFn: () => api<VoiceState>("GET", "/api/settings/voice"),
    refetchInterval: (q) => (q.state.data?.models.some((m) => m.state === "downloading") ? 2000 : false),
  });
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [checked, setChecked] = useState<{ ok: boolean; detail: string } | null>(null);
  const [busy, setBusy] = useState(false);
  if (!data) return null;
  const field = (name: string) => data.fields.find((f) => f.variable === name)!;
  const saved = (name: string) => (field(name).secret ? "" : (field(name).value ?? ""));
  const current = (name: string) => draft[name] ?? saved(name);
  const set = (name: string, value: string) => {
    setDraft((d) => ({ ...d, [name]: value }));
    setChecked(null);
  };
  const provider = (draft.AIOS_TRANSCRIBE_PROVIDER as VoiceState["provider"] | undefined) ?? data.provider;
  const localModel = current("AIOS_TRANSCRIBE_LOCAL_MODEL") || data.local_model;
  const changes = Object.fromEntries(Object.entries(draft).filter(([name, value]) => value.trim() && value.trim() !== saved(name)));
  const dirty = Object.keys(changes).length > 0;
  const replace = (state: VoiceState) => queryClient.setQueryData(["settings-voice"], state);

  const save = async () => {
    try {
      replace(await api<VoiceState>("PUT", "/api/settings/voice", { values: changes }));
      setDraft({});
      toast.success("Saved. The next recording uses it.");
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const check = async () => {
    setBusy(true);
    try {
      setChecked(await api<{ ok: boolean; detail: string }>("POST", "/api/settings/voice/check"));
    } catch (e) {
      setChecked({ ok: false, detail: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };
  const download = async (name: string) => {
    try {
      replace(await api<VoiceState>("POST", `/api/settings/voice/models/${name}`));
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const remove = async (name: string) => {
    if (!confirm(`Delete the model ${name}? It can be downloaded again.`)) return;
    try {
      replace(await api<VoiceState>("DELETE", `/api/settings/voice/models/${name}`));
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  const source = (f: VoiceField) =>
    f.source === "variable" ? <Badge variant="success">set</Badge> : f.source === "environment" ? <Badge variant="warning">from the environment</Badge> : <Badge variant="secondary">not set</Badge>;
  const text = (name: string, label: string, placeholder: string, hint?: ReactNode, className = "font-mono") => {
    const f = field(name);
    return (
      <Label>
        <span className="flex items-center gap-2">
          {label} <code className="text-xs font-normal text-muted-foreground">{name}</code> {source(f)}
        </span>
        <Input
          type={f.secret ? "password" : "text"}
          autoComplete="off"
          className={className}
          placeholder={f.secret ? (f.source === "variable" ? "Set. Leave empty to keep it; type to replace it." : f.source === "environment" ? "Taken from the environment. Type to set it here instead." : placeholder) : placeholder}
          value={current(name)}
          onChange={(e) => set(name, e.target.value)}
        />
        {hint ? <Hint>{hint}</Hint> : null}
      </Label>
    );
  };

  return (
    <SectionCard
      title="Voice"
      description="Speech to text, for voice notes in Slack and Teams, the microphone in the chats and the voice page. Applies to the next recording, no restart needed."
      dirty={dirty}
      onSave={() => void save()}
    >
      <Label>
        <span className="flex items-center gap-2">
          Service <code className="text-xs font-normal text-muted-foreground">AIOS_TRANSCRIBE_PROVIDER</code> {source(field("AIOS_TRANSCRIBE_PROVIDER"))}
        </span>
        <NativeSelect className="w-64" value={provider} onChange={(e) => set("AIOS_TRANSCRIBE_PROVIDER", e.target.value)}>
          {(Object.keys(PROVIDERS) as VoiceState["provider"][]).map((p) => (
            <option key={p} value={p}>
              {PROVIDERS[p]}
            </option>
          ))}
        </NativeSelect>
        <Hint>
          {provider === "local"
            ? "A Whisper model runs inside ai-os: no recording leaves it and nothing is billed, but it takes the CPU while it writes. The model is not part of ai-os: download it below."
            : provider === "openai"
              ? "Recordings go to OpenAI and are billed to the key's account."
              : "Recordings go to a transcription model deployed in your own Azure account (whisper or gpt-4o-transcribe), billed on the Azure invoice."}
        </Hint>
      </Label>

      {provider === "local" ? (
        <div className="space-y-2">
          <div className="text-sm font-medium">Model</div>
          <div className="divide-y rounded-lg border">
            {data.models.map((m) => (
              <div key={m.name} className="flex flex-wrap items-center gap-3 px-3 py-2">
                <input type="radio" name="voice-model" aria-label={`Use ${m.name}`} checked={localModel === m.name} onChange={() => set("AIOS_TRANSCRIBE_LOCAL_MODEL", m.name)} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 text-sm font-medium">
                    <span className="font-mono">{m.name}</span>
                    {m.state === "ready" ? <Badge variant="success">downloaded</Badge> : m.state === "failed" ? <Badge variant="destructive">failed</Badge> : null}
                  </div>
                  <div className="text-xs text-muted-foreground">
                    {m.note}, about {m.size_mb >= 1000 ? `${(m.size_mb / 1000).toFixed(1)} GB` : `${m.size_mb} MB`}
                    {m.state === "downloading" ? ` · downloading, ${m.downloaded_mb} MB so far` : ""}
                    {m.error ? ` · ${m.error}` : ""}
                  </div>
                </div>
                {m.state === "downloading" ? (
                  <Loader2 className="size-4 animate-spin text-muted-foreground" />
                ) : m.state === "ready" ? (
                  <Button size="sm" variant="outline" onClick={() => void remove(m.name)}>
                    <Trash2 /> Delete
                  </Button>
                ) : (
                  <Button size="sm" variant="outline" onClick={() => void download(m.name)}>
                    <Download /> Download
                  </Button>
                )}
              </div>
            ))}
          </div>
          <Hint>Kept in the data dir (models/whisper), left out of backups. Only the chosen one is used; the others can be deleted.</Hint>
        </div>
      ) : null}

      {provider === "openai" ? (
        <>
          {text("OPENAI_API_KEY", "OpenAI API key", "sk-…", "platform.openai.com → API keys.")}
          {text("AIOS_TRANSCRIBE_OPENAI_MODEL", "Model", "whisper-1", "whisper-1, gpt-4o-transcribe or gpt-4o-mini-transcribe. Empty: whisper-1.", "w-72 font-mono")}
        </>
      ) : null}

      {provider === "azure" ? (
        <>
          {text("AZURE_OPENAI_ENDPOINT", "Endpoint", "https://<resource>.openai.azure.com", "The resource's endpoint, from the Azure portal (Keys and Endpoint).")}
          {text("AZURE_OPENAI_API_KEY", "Key", "Key 1 or Key 2 of the resource")}
          {text("AIOS_TRANSCRIBE_AZURE_DEPLOYMENT", "Deployment", "e.g. whisper", "The name you gave the deployment of whisper or gpt-4o-transcribe.", "w-72 font-mono")}
        </>
      ) : null}

      {text("AIOS_TRANSCRIBE_LANGUAGE", "Language", "e.g. de", "Two letters (de, en, fr…). Empty: the model finds out itself, which sometimes guesses wrong on short notes.", "w-40 font-mono")}

      <div className="flex flex-wrap items-center gap-2">
        <Button variant="outline" onClick={check} disabled={busy || dirty} title={dirty ? "Save first" : undefined}>
          {busy ? <Loader2 className="animate-spin" /> : <PlugZap />} Test
        </Button>
        {checked ? (
          <span className={cn("flex items-center gap-1.5 text-sm", checked.ok ? "text-success" : "text-destructive")}>
            {checked.ok ? <CheckCircle2 className="size-4" /> : <XCircle className="size-4" />} {checked.detail}
          </span>
        ) : (
          <span className="text-sm text-muted-foreground">{dirty ? "Save, then test." : data.available ? "Ready." : "Not ready yet."}</span>
        )}
      </div>
    </SectionCard>
  );
}

// ─── Data permissions ────────────────────────────────────────────────────────────

const ACCESS: Record<string, string> = { none: "No access", read: "Read", ask: "Read, write after a yes", write: "Read and write" };
const COLLECTION_HINT: Record<string, string> = {
  users: "people ai-os knows, their accounts and notes",
  groups: "groups and their rights",
  conversations: "chats and their messages",
  approvals: "questions asked and answered",
  memories: "what agents keep for later",
  triggers: "runs started on time or by webhook",
};

/** One setting per collection of stored data (`data:<name>`), as in aios.yaml: a
 * collection it does not name is No access for every agent. */
function DataSettings({ value, defaults, onChange }: { value: Record<string, string>; defaults: Record<string, string>; onChange: (v: Record<string, string>) => void }) {
  return (
    <div className="space-y-2">
      <div className="text-sm font-medium">Data</div>
      <Hint>
        How far agents reach into ai-os's own data through the data tools: the default every agent has, unless its own page gives it less. Agents, skills, connectors and variables are never reachable: an agent that could change those could grant itself anything.
      </Hint>
      <div className="divide-y rounded-lg border">
        {Object.keys(defaults).map((name) => (
          <div key={name} className="flex flex-wrap items-center gap-3 px-3 py-2">
            <div className="min-w-0 flex-1">
              <div className="text-sm font-medium">{name}</div>
              <div className="text-xs text-muted-foreground">{COLLECTION_HINT[name] ?? ""}</div>
            </div>
            <NativeSelect
              aria-label={`Data access to ${name}`}
              className="w-auto min-w-44"
              value={value[name] && value[name] !== "none" ? value[name] : ""}
              onChange={(e) => {
                const next = { ...value };
                if (e.target.value) next[name] = e.target.value;
                else delete next[name];
                onChange(next);
              }}
            >
              <option value="">{ACCESS.none}</option>
              {Object.entries(ACCESS)
                .filter(([k]) => k !== "none")
                .map(([k, label]) => (
                  <option key={k} value={k}>
                    {label}
                  </option>
                ))}
            </NativeSelect>
          </div>
        ))}
      </div>
    </div>
  );
}
