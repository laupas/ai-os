import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpen, CheckCircle2, Download, Loader2, PlugZap, Plus, RefreshCw, Save, Trash2, Volume2, X, XCircle } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import { toast } from "sonner";
import { AI_NOTICE } from "@/components/ai-notice";
import { AllowRulesList } from "@/components/allow-rules-list";
import { IconsCard } from "@/components/icons-card";
import { ErrorBox, Loading } from "@/components/page";
import { useConfirm } from "@/lib/confirm";
import { SettingsFields, type Schema, type Values } from "@/components/schema-form";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { CheckRow } from "@/components/ui/checkbox";
import { Hint, Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import { locale, tr, useT } from "@/i18n/i18n";
import { isLanguage, LANGUAGES, nativeName, SOURCE } from "@/i18n/languages";
import { approvalRulesMessages } from "@/i18n/messages/approval-rules";
import { commonMessages } from "@/i18n/messages/common";
import { settingsSectionsMessages } from "@/i18n/messages/settings-sections";
import { Switch } from "@/components/ui/switch";
import { api, type AgentsData, type SettingsSections, type ToolApproval } from "@/lib/api";
import { useUnsaved } from "@/lib/router";
import { cn } from "@/lib/utils";
import { unlockedPlayer } from "@/pages/voice/speaker";

// The aios.yaml sections the forms edit, one PUT per section. What is not set
// stays out of the file, so its default applies; each save is a commit and
// applies at once. Approvals and Data access are two views of `permissions`: each
// saves its own keys and keeps the other's.

type Section = SettingsSections["sections"][string];
type SectionsKey = keyof (typeof settingsSectionsMessages)["en"];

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
      toast.success(tr(settingsSectionsMessages)("savedCommitted"));
      return true;
    } catch (e) {
      toast.error((e as Error).message);
      return false;
    }
  };
}

function SectionCard({ title, description, dirty, onSave, children }: { title: string; description: ReactNode; dirty: boolean; onSave: () => void; children: ReactNode }) {
  useUnsaved(dirty);
  const tc = useT(commonMessages);
  return (
    <Card className="max-w-3xl">
      <CardHeader className="flex-row items-start gap-3">
        <div className="flex-1">
          <CardTitle>{title}</CardTitle>
          <CardDescription>{description}</CardDescription>
        </div>
        <Button onClick={onSave} disabled={!dirty}>
          <Save /> {tc("save")}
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
  const t = useT(settingsSectionsMessages);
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
        <span className="text-sm font-normal text-muted-foreground">{unit === "minutes" ? t("unitMinutes") : t("unitHours")}</span>
      </span>
      <Hint>{hint}</Hint>
    </Label>
  );
}

// ─── General ────────────────────────────────────────────────────────────────

export function GeneralPanel() {
  return (
    <div className="space-y-3">
      <Loaded>{(s) => <GeneralForm key={JSON.stringify([s.timezone.value, s.language.value, s.triggers.value])} timezone={s.timezone} language={s.language} triggers={s.triggers} />}</Loaded>
      <Loaded>{(s) => <RateLimitsCard key={JSON.stringify(s.rate_limits.value)} section={s.rate_limits} />}</Loaded>
      <Loaded>{(s) => <AiNoticeCard key={JSON.stringify(s.ai_notice.value)} section={s.ai_notice} />}</Loaded>
      <Loaded>{(s) => <IconsCard key={JSON.stringify(s.icons.value)} section={s.icons} />}</Loaded>
      <Loaded>{(s) => <ApiDocsCard section={s.api_docs} />}</Loaded>
    </div>
  );
}

function GeneralForm({ timezone, language, triggers }: { timezone: Section; language: Section; triggers: Section }) {
  const [zone, setZone] = useState((timezone.value as string | null) ?? "");
  const [lang, setLang] = useState((language.value as string | null) ?? "");
  const [trig, setTrig] = useState<Values>(isPlain(triggers.value) ? triggers.value : {});
  const save = useSave();
  const t = useT(settingsSectionsMessages);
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
    now = new Date().toLocaleString(locale(), { timeZone: effective, weekday: "short", hour: "2-digit", minute: "2-digit" });
  } catch {
    now = "";
  }
  const zoneDirty = zone !== ((timezone.value as string | null) ?? "");
  const langDirty = lang !== ((language.value as string | null) ?? "");
  const trigDirty = JSON.stringify(trig) !== JSON.stringify(isPlain(triggers.value) ? triggers.value : {});
  const onSave = () => {
    const changes: Record<string, unknown> = {};
    if (zoneDirty) changes.timezone = zone || null;
    if (langDirty) changes.language = lang || null;
    if (trigDirty) changes.triggers = Object.keys(trig).length ? trig : null;
    void save(changes);
  };
  return (
    <SectionCard title={t("generalTitle")} description={t("generalDescription")} dirty={zoneDirty || langDirty || trigDirty} onSave={onSave}>
      <Label>
        {t("timeZone")}
        <Input list="aios-timezones" className="max-w-sm" placeholder={timezone.schema.default} value={zone} onChange={(e) => setZone(e.target.value.trim())} />
        <datalist id="aios-timezones">
          {zones.map((z) => (
            <option key={z} value={z} />
          ))}
        </datalist>
        <Hint>
          {t("timeZoneHint")} {now ? t("nowThere", { now }) : t("unknownZone")}
        </Hint>
      </Label>
      <Label>
        {t("language")}
        <NativeSelect className="w-auto min-w-56" value={lang} onChange={(e) => setLang(e.target.value)}>
          <option value="">{t("languageDefault", { language: nativeName(isLanguage(language.schema.default) ? language.schema.default : SOURCE) })}</option>
          {LANGUAGES.map((l) => (
            <option key={l.code} value={l.code}>
              {l.label}
            </option>
          ))}
        </NativeSelect>
        <Hint>{t("languageHint")}</Hint>
      </Label>
      <div className="space-y-2">
        <div className="text-sm font-medium">{t("triggers")}</div>
        <SettingsFields schema={only(triggers.schema, ["enabled", "tick_seconds"])} values={trig} onChange={setTrig} />
      </div>
    </SectionCard>
  );
}

// Labels and hints are message keys, translated at render.
const LIMITS: { key: string; label: SectionsKey; hint: SectionsKey }[] = [
  { key: "messages_per_minute", label: "limitMessages", hint: "limitMessagesHint" },
  { key: "reads_per_minute", label: "limitReads", hint: "limitReadsHint" },
  { key: "writes_per_minute", label: "limitWrites", hint: "limitWritesHint" },
  { key: "visitor_messages_per_minute", label: "limitVisitors", hint: "limitVisitorsHint" },
  { key: "login_per_minute", label: "limitLogin", hint: "limitLoginHint" },
  { key: "hooks_per_minute", label: "limitHooks", hint: "limitHooksHint" },
  { key: "hook_failures", label: "limitHookFailures", hint: "limitHookFailuresHint" },
  { key: "hook_block_minutes", label: "limitHookBlock", hint: "limitHookBlockHint" },
];

/** How often the console answers before "too many requests" (429). Applies at once. */
function RateLimitsCard({ section }: { section: Section }) {
  const queryClient = useQueryClient();
  const t = useT(settingsSectionsMessages);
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
      toast.success(t("rateLimitsSaved"));
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  return (
    <SectionCard
      title={t("rateLimitsTitle")}
      description={t("rateLimitsDescription")}
      dirty={dirty}
      onSave={() => void save()}
    >
      <label className="flex items-center gap-3 text-sm font-medium">
        <Switch checked={enabled} onCheckedChange={(on) => setValues((v) => ({ ...v, enabled: on ? undefined : false }))} /> {t("limitRequests")}
      </label>
      {enabled ? (
        <div className="grid gap-4 sm:grid-cols-2">
          {LIMITS.map((l) => (
            <Label key={l.key}>
              {t(l.label)}
              <Input
                type="number"
                min={1}
                className="w-32"
                placeholder={defaults(l.key)}
                value={values[l.key] === undefined ? "" : String(values[l.key])}
                onChange={(e) => setValues((v) => ({ ...v, [l.key]: e.target.value === "" ? undefined : Number(e.target.value) }))}
              />
              <Hint>{t(l.hint)}</Hint>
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
  const t = useT(settingsSectionsMessages);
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
      toast.success(t("aiNoticeSaved"));
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const preview = (text.trim() || fallback).replaceAll("{user}", "Alice");
  return (
    <SectionCard
      title={t("aiNoticeTitle")}
      description={t("aiNoticeDescription")}
      dirty={dirty}
      onSave={() => void save()}
    >
      <label className="flex items-center gap-3 text-sm font-medium">
        <Switch checked={chat} onCheckedChange={setChat} /> {t("chatNoticeSwitch")}
      </label>
      {chat ? (
        <Label>
          {t("notice")}
          <Input placeholder={chatFallback} value={chatText} onChange={(e) => setChatText(e.target.value)} />
          <Hint>{t("noticeHint")}</Hint>
        </Label>
      ) : (
        <Hint>{t("chatNoticeOff")}</Hint>
      )}
      <label className="flex items-center gap-3 text-sm font-medium">
        <Switch checked={on} onCheckedChange={setOn} /> {t("footerSwitch")}
      </label>
      {on ? (
        <Label>
          {t("footer")}
          <Input placeholder={fallback} value={text} onChange={(e) => setText(e.target.value)} />
          <Hint>
            {t.rich("footerHint", { code: <code>{"{user}"}</code>, example: <em>{preview}</em> })}
          </Hint>
        </Label>
      ) : (
        <Hint>{t("footerOff")}</Hint>
      )}
    </SectionCard>
  );
}

/** One switch: the API's OpenAPI description and a Swagger page, for administrators. Applies at once. */
function ApiDocsCard({ section }: { section: Section }) {
  const queryClient = useQueryClient();
  const [busy, setBusy] = useState(false);
  const t = useT(settingsSectionsMessages);
  const on = isPlain(section.value) && section.value.enabled === true;
  const toggle = async (enabled: boolean) => {
    setBusy(true);
    try {
      await api("PUT", "/api/settings/sections/api_docs", { value: enabled ? { enabled: true } : null });
      await queryClient.invalidateQueries({ queryKey: ["settings-sections"] });
      toast.success(enabled ? t("apiDocsOn") : t("apiDocsOff"));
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
          <CardTitle>{t("apiDocsTitle")}</CardTitle>
          <CardDescription>{t("apiDocsDescription")}</CardDescription>
        </div>
        <Switch checked={on} disabled={busy} onCheckedChange={(v) => void toggle(v)} aria-label={t("apiDocsTitle")} />
      </CardHeader>
      {on ? (
        <CardContent className="flex flex-wrap gap-2">
          <Button asChild variant="outline" size="sm">
            <a href="/api/docs" target="_blank" rel="noreferrer">
              <BookOpen /> {t("openApiDocs")}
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

const MODELS: { value: string; label: SectionsKey }[] = [
  { value: "", label: "modelDefault" },
  { value: "opus", label: "modelOpus" },
  { value: "sonnet", label: "modelSonnet" },
  { value: "haiku", label: "modelHaiku" },
];

/** Built-in Claude Code tools that may be offered. Never Bash: the process
 * environment holds every secret, and the server refuses it too. */
const BUILTIN_TOOLS: [string, SectionsKey][] = [
  ["Task", "toolTask"],
  ["Skill", "toolSkill"],
  ["TodoWrite", "toolTodoWrite"],
  ["WebSearch", "toolWebSearch"],
  ["WebFetch", "toolWebFetch"],
  ["Read", "toolRead"],
  ["Grep", "toolGrep"],
  ["Glob", "toolGlob"],
  ["Edit", "toolEdit"],
  ["Write", "toolWrite"],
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
  const t = useT(settingsSectionsMessages);
  const schema = section.schema.$ref ? section.schema.$defs[String(section.schema.$ref).split("/").pop()!] : section.schema;
  const defaults: string[] = schema.properties.builtin_tools.default;
  const tools = (values.builtin_tools as string[] | undefined) ?? defaults;
  const managerDefaults: string[] = schema.properties.manager_builtin_tools?.default ?? [];
  const managerTools = (values.manager_builtin_tools as string[] | undefined) ?? managerDefaults;
  const toggleManager = (tool: string, on: boolean) => {
    const next = on ? [...managerTools, tool] : managerTools.filter((x) => x !== tool);
    set("manager_builtin_tools", JSON.stringify([...next].sort()) === JSON.stringify([...managerDefaults].sort()) ? undefined : next);
  };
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
  const offered: [string, SectionsKey | ""][] = [...BUILTIN_TOOLS, ...tools.filter((t) => !BUILTIN_TOOLS.some(([b]) => b === t)).map((t): [string, ""] => [t, ""])];
  return (
    <SectionCard
      title={t("agentsTitle")}
      description={t("agentsDescription")}
      dirty={dirty}
      onSave={() => void save({ agent: Object.keys(values).length ? values : null })}
    >
      <Label>
        {t("defaultModel")}
        <span className="flex flex-wrap gap-2">
          <NativeSelect className="w-auto min-w-56" value={custom ? "custom" : model} onChange={(e) => set("model", e.target.value === "custom" ? "claude-" : e.target.value || undefined)}>
            {MODELS.map((m) => (
              <option key={m.value} value={m.value}>
                {t(m.label)}
              </option>
            ))}
            <option value="custom">{t("anotherModel")}</option>
          </NativeSelect>
          {custom ? <Input className="w-64 font-mono" value={model} onChange={(e) => set("model", e.target.value.trim() || undefined)} /> : null}
        </span>
        <Hint>{t("defaultModelHint")}</Hint>
      </Label>

      <div className="space-y-2">
        <div className="text-sm font-medium">{t("builtinTools")}</div>
        <Hint>{t.rich("builtinToolsHint", { files: <code>files</code> })}</Hint>
        <div className="grid gap-x-6 gap-y-1 sm:grid-cols-2">
          {offered.map(([tool, what]) => (
            <CheckRow
              key={tool}
              checked={tools.includes(tool)}
              onChange={(on) => toggle(tool, on)}
              label={
                <span>
                  <code className="text-xs">{tool}</code>
                  {what ? <span className="text-muted-foreground"> · {t(what)}</span> : null}
                  {FILE_TOOLS.has(tool) ? <Badge variant="outline" className="ml-1.5">{t("filesBadge")}</Badge> : null}
                </span>
              }
            />
          ))}
        </div>
        {values.builtin_tools === undefined ? <Hint>{t("defaultSet")}</Hint> : null}
      </div>

      <div className="space-y-2">
        <div className="text-sm font-medium">{t("managerTools")}</div>
        <Hint>{t("managerToolsHint")}</Hint>
        <div className="grid gap-x-6 gap-y-1 sm:grid-cols-2">
          {offered
            .filter(([tool]) => tools.includes(tool) && tool !== "Task" && tool !== "Skill")
            .map(([tool]) => (
              <CheckRow
                key={tool}
                checked={managerTools.includes(tool)}
                onChange={(on) => toggleManager(tool, on)}
                label={
                  <span>
                    <code className="text-xs">{tool}</code>
                    {FILE_TOOLS.has(tool) ? <Badge variant="outline" className="ml-1.5">{t("filesBadge")}</Badge> : null}
                  </span>
                }
              />
            ))}
        </div>
        {values.manager_builtin_tools === undefined ? <Hint>{t("managerToolsDefault")}</Hint> : null}
      </div>

      <DurationField
        label={t("turnTimeLimit")}
        hint={t("turnTimeLimitHint")}
        seconds={values.turn_timeout_seconds as number | undefined}
        fallback={schema.properties.turn_timeout_seconds.default}
        unit="minutes"
        onChange={(s) => set("turn_timeout_seconds", s)}
      />
      <DurationField
        label={t("runnerWait")}
        hint={t("runnerWaitHint")}
        seconds={values.runner_wait_seconds as number | undefined}
        fallback={schema.properties.runner_wait_seconds.default}
        unit="minutes"
        onChange={(s) => set("runner_wait_seconds", s)}
      />
    </SectionCard>
  );
}

// ─── ai-os's own turns (shown on Runners) ──────────────────────────────────

const SERVER_FIELDS: [string, SectionsKey, number, SectionsKey][] = [
  ["max_parallel_turns", "serverParallel", 1, "serverParallelHint"],
  ["max_queued_turns", "serverQueued", 0, "serverQueuedHint"],
  ["overflow_after_seconds", "serverOverflow", 0, "serverOverflowHint"],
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
  const t = useT(settingsSectionsMessages);
  const tc = useT(commonMessages);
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
      toast.success(t("serverSaved"));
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
          {t(label)}
          <Input
            type="number"
            min={min}
            step="any"
            className="w-32"
            placeholder={String(schema.properties[key]?.default ?? "")}
            value={values[key] === undefined ? "" : String(values[key])}
            onChange={(e) => set(key, e.target.value === "" ? undefined : Number(e.target.value))}
          />
          <Hint>{t(hint)}</Hint>
        </Label>
      ))}
      <Button type="submit" disabled={busy || JSON.stringify(values) === JSON.stringify(initial)}>
        <Save /> {tc("save")}
      </Button>
    </form>
  );
}

// ─── Approvals ──────────────────────────────────────────────────────────────

export function PermissionsPanel() {
  const rules = useT(approvalRulesMessages);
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
      <AllowRulesList filter="" description={rules("rulesDescription")} />
    </div>
  );
}

/** Starts the connectors whose tools are not known yet (or all of them, to refresh),
 * the way the Connectors page's Start does, so their tools can be picked below. */
function ToolLookup({ data }: { data: AgentsData | undefined }) {
  const queryClient = useQueryClient();
  const [running, setRunning] = useState<string[]>([]);
  const t = useT(settingsSectionsMessages);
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
    if (failed.length) toast.error(t("notStarted", { list: failed.join("; ") }));
    else toast.success(t("toolsLookedUp"));
  };
  return (
    <Card className="flex max-w-3xl flex-wrap items-center gap-3 p-4">
      <p className="min-w-0 flex-1 text-sm text-muted-foreground">
        {running.length
          ? t("starting", { names: running.join(", ") })
          : unknown.length
            ? t("toolsUnknown", { names: unknown.map((c) => c.name).join(", ") })
            : t("allKnown")}
      </p>
      <Button variant="outline" onClick={look} disabled={running.length > 0}>
        {running.length ? <Loader2 className="animate-spin" /> : <RefreshCw />} {unknown.length ? t("lookUp") : t("refreshTools")}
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
    ruleDays: raw.rule_days as number | undefined,
    tools: { ...toolSettings(raw), ...current.tools } as Record<string, ToolApproval>,
    // By collection name; `*` for all of them.
    data: Object.fromEntries(Object.entries(current.data).map(([k, v]) => [k.slice(5), v])) as Record<string, string>,
  };
  const [values, setValues] = useState(initial);
  const save = useSave();
  const t = useT(settingsSectionsMessages);
  const rules = useT(approvalRulesMessages);
  const schema = approval.schema.$ref ? approval.schema.$defs[String(approval.schema.$ref).split("/").pop()!] : approval.schema;
  const migrated = "always" in raw || "deny" in raw || "tools" in raw;
  const dirty = migrated || JSON.stringify(values) !== JSON.stringify(initial);
  const body = () => ({
    permissions: orNull({ ...values.tools, ...Object.fromEntries(Object.entries(values.data).map(([k, v]) => [`data:${k}`, v])) }),
    // `approval` keeps only the timeout and how long a chat's "allow from now on" lasts.
    approval: orNull({
      ...(values.timeout !== undefined ? { timeout_seconds: values.timeout } : {}),
      ...(values.ruleDays !== undefined ? { rule_days: values.ruleDays } : {}),
    }),
  });
  return (
    <SectionCard
      title={t("permissionsTitle")}
      description={t("permissionsDescription")}
      dirty={dirty}
      onSave={() => void save(body())}
    >
      {migrated ? <Hint>{t("migrated")}</Hint> : null}
      <ToolSettings value={values.tools} known={known} connectors={connectors} onChange={(tools) => setValues((v) => ({ ...v, tools }))} />
      <DataSettings value={values.data} defaults={defaults} onChange={(data) => setValues((v) => ({ ...v, data }))} />
      <DurationField
        label={t("answerWithin")}
        hint={t("answerWithinHint")}
        seconds={values.timeout}
        fallback={schema.properties.timeout_seconds.default}
        unit="hours"
        onChange={(timeout) => setValues((v) => ({ ...v, timeout }))}
      />
      <label className="flex flex-col gap-1 text-sm">
        {rules("ruleDays")}
        <Input
          type="number"
          min={0}
          max={365}
          className="w-28"
          placeholder={String(schema.properties.rule_days?.default ?? 30)}
          value={values.ruleDays ?? ""}
          onChange={(e) =>
            setValues((v) => ({ ...v, ruleDays: e.target.value === "" ? undefined : Number(e.target.value) }))
          }
        />
        <Hint>{rules("ruleDaysHint")}</Hint>
      </label>
    </SectionCard>
  );
}

const APPROVAL_LABEL: Record<ToolApproval, SectionsKey> = { ask: "approvalAsk", allow: "approvalAllow", deny: "approvalDeny" };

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
  const t = useT(settingsSectionsMessages);
  const tc = useT(commonMessages);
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
    if (server && !connectors.includes(server)) return t("noSuchConnector");
    if (name.endsWith("__*")) return null;
    return t("notSeenYet");
  };
  const names = Object.keys(value).sort();
  const offered = [...known, ...connectors.map((c) => `mcp__${c}__*`)].filter((t) => !(t in value)).sort();
  return (
    <div className="space-y-2">
      <div className="text-sm font-medium">{t("tools")}</div>
      <Hint>{t("toolsHint")}</Hint>
      {names.length === 0 ? <div className="text-sm text-muted-foreground">{t("noTools")}</div> : null}
      <div className="divide-y rounded-md border">
        {names.map((name) => (
          <div key={name} className="flex flex-wrap items-center gap-2 px-2 py-1.5">
            <code className="min-w-0 flex-1 truncate text-xs">{name}</code>
            {state(name) ? <Badge variant="warning">{state(name)}</Badge> : null}
            <NativeSelect
              aria-label={t("approvalFor", { name })}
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
              aria-label={t("removeName", { name })}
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
        <Input list="approval-tools" className="min-w-0 flex-1 font-mono text-xs md:text-xs" placeholder={t("toolPlaceholder")} value={draft} onChange={(e) => setDraft(e.target.value)} />
        <datalist id="approval-tools">
          {offered.map((t) => (
            <option key={t} value={t} />
          ))}
        </datalist>
        <NativeSelect aria-label={t("approval")} className="w-36" value={choice} onChange={(e) => setChoice(e.target.value as ToolApproval)}>
          {(Object.keys(APPROVAL_LABEL) as ToolApproval[]).map((k) => (
            <option key={k} value={k}>
              {APPROVAL_LABEL[k]}
            </option>
          ))}
        </NativeSelect>
        <Button type="submit" variant="outline" disabled={!draft.trim()}>
          <Plus /> {tc("add")}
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

// "local" is a message key; the others are product names.
const PROVIDERS: Record<VoiceState["provider"], string> = {
  local: "providerLocal",
  openai: "OpenAI",
  azure: "Azure OpenAI",
};

export function VoicePanel() {
  const queryClient = useQueryClient();
  const { data, error } = useQuery({
    queryKey: ["settings-voice"],
    queryFn: () => api<VoiceState>("GET", "/api/settings/voice"),
    refetchInterval: (q) => (q.state.data?.models.some((m) => m.state === "downloading") ? 2000 : false),
  });
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [checked, setChecked] = useState<{ ok: boolean; detail: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const t = useT(settingsSectionsMessages);
  const tc = useT(commonMessages);
  const ask = useConfirm();
  if (!data) return error ? <ErrorBox error={error} /> : <Loading />;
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
      toast.success(t("voiceSaved"));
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
    if (!(await ask({ title: t("deleteModel", { name }), action: tc("delete"), destructive: true }))) return;
    try {
      replace(await api<VoiceState>("DELETE", `/api/settings/voice/models/${name}`));
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  const source = (f: VoiceField) =>
    f.source === "variable" ? (
      <Badge variant="success">{t("sourceSet")}</Badge>
    ) : f.source === "environment" ? (
      <Badge variant="warning">{t("sourceEnvironment")}</Badge>
    ) : (
      <Badge variant="secondary">{t("sourceNotSet")}</Badge>
    );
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
          placeholder={f.secret ? (f.source === "variable" ? t("placeholderSet") : f.source === "environment" ? t("placeholderEnvironment") : placeholder) : placeholder}
          value={current(name)}
          onChange={(e) => set(name, e.target.value)}
        />
        {hint ? <Hint>{hint}</Hint> : null}
      </Label>
    );
  };

  return (
    <SectionCard
      title={t("voiceTitle")}
      description={t("voiceDescription")}
      dirty={dirty}
      onSave={() => void save()}
    >
      <Label>
        <span className="flex items-center gap-2">
          {t("service")} <code className="text-xs font-normal text-muted-foreground">AIOS_TRANSCRIBE_PROVIDER</code> {source(field("AIOS_TRANSCRIBE_PROVIDER"))}
        </span>
        <NativeSelect className="w-64" value={provider} onChange={(e) => set("AIOS_TRANSCRIBE_PROVIDER", e.target.value)}>
          {(Object.keys(PROVIDERS) as VoiceState["provider"][]).map((p) => (
            <option key={p} value={p}>
              {p === "local" ? t("providerLocal") : PROVIDERS[p]}
            </option>
          ))}
        </NativeSelect>
        <Hint>
          {provider === "local"
            ? t("hintLocal")
            : provider === "openai"
              ? t("hintOpenai")
              : t("hintAzure")}
        </Hint>
      </Label>

      {provider === "local" ? (
        <div className="space-y-2">
          <div className="text-sm font-medium">{t("model")}</div>
          <div className="divide-y rounded-lg border">
            {data.models.map((m) => (
              <div key={m.name} className="flex flex-wrap items-center gap-3 px-3 py-2">
                <input type="radio" name="voice-model" aria-label={t("useModel", { name: m.name })} checked={localModel === m.name} onChange={() => set("AIOS_TRANSCRIBE_LOCAL_MODEL", m.name)} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 text-sm font-medium">
                    <span className="font-mono">{m.name}</span>
                    {m.state === "ready" ? <Badge variant="success">{t("downloaded")}</Badge> : m.state === "failed" ? <Badge variant="destructive">{t("failed")}</Badge> : null}
                  </div>
                  <div className="text-xs text-muted-foreground">
                    {t("modelSize", { note: m.note, size: m.size_mb >= 1000 ? `${(m.size_mb / 1000).toFixed(1)} GB` : `${m.size_mb} MB` })}
                    {m.state === "downloading" ? t("downloadingSoFar", { mb: m.downloaded_mb }) : ""}
                    {m.error ? ` · ${m.error}` : ""}
                  </div>
                </div>
                {m.state === "downloading" ? (
                  <Loader2 className="size-4 animate-spin text-muted-foreground" />
                ) : m.state === "ready" ? (
                  <Button size="sm" variant="outline" onClick={() => void remove(m.name)}>
                    <Trash2 /> {tc("delete")}
                  </Button>
                ) : (
                  <Button size="sm" variant="outline" onClick={() => void download(m.name)}>
                    <Download /> {t("download")}
                  </Button>
                )}
              </div>
            ))}
          </div>
          <Hint>{t("modelsHint")}</Hint>
        </div>
      ) : null}

      {provider === "openai" ? (
        <>
          {text("OPENAI_API_KEY", t("openaiKey"), "sk-…", t("openaiKeyHint"))}
          {text("AIOS_TRANSCRIBE_OPENAI_MODEL", t("model"), "whisper-1", t("openaiModelHint"), "w-72 font-mono")}
        </>
      ) : null}

      {provider === "azure" ? (
        <>
          {text("AZURE_OPENAI_ENDPOINT", t("endpoint"), "https://<resource>.openai.azure.com", t("endpointHint"))}
          {text("AZURE_OPENAI_API_KEY", t("key"), t("keyPlaceholder"))}
          {text("AIOS_TRANSCRIBE_AZURE_DEPLOYMENT", t("deployment"), t("deploymentPlaceholder"), t("deploymentHint"), "w-72 font-mono")}
        </>
      ) : null}

      {text("AIOS_TRANSCRIBE_LANGUAGE", t("language"), t("languagePlaceholder"), t("languageVoiceHint"), "w-40 font-mono")}

      <div className="flex flex-wrap items-center gap-2">
        <Button variant="outline" onClick={check} disabled={busy || dirty} title={dirty ? t("saveFirst") : undefined}>
          {busy ? <Loader2 className="animate-spin" /> : <PlugZap />} {t("test")}
        </Button>
        {checked ? (
          <span className={cn("flex items-center gap-1.5 text-sm", checked.ok ? "text-success" : "text-destructive")}>
            {checked.ok ? <CheckCircle2 className="size-4" /> : <XCircle className="size-4" />} {checked.detail}
          </span>
        ) : (
          <span className="text-sm text-muted-foreground">{dirty ? t("saveThenTest") : data.available ? t("ready") : t("notReady")}</span>
        )}
      </div>
    </SectionCard>
  );
}

// ─── Speech output ────────────────────────────────────────────────────────────

interface SpeechState {
  provider: "openai" | "azure" | "off";
  available: boolean;
  voice: string;
  voices: string[];
  fields: VoiceField[];
}

const SPEECH_PROVIDERS: SpeechState["provider"][] = ["openai", "azure", "off"];

export function SpeechOutputPanel() {
  const queryClient = useQueryClient();
  const { data, error } = useQuery({
    queryKey: ["settings-speech"],
    queryFn: () => api<SpeechState>("GET", "/api/settings/speech"),
  });
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [checked, setChecked] = useState<{ ok: boolean; detail: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [playing, setPlaying] = useState(false);
  const t = useT(settingsSectionsMessages);
  if (!data) return error ? <ErrorBox error={error} /> : <Loading />;
  const field = (name: string) => data.fields.find((f) => f.variable === name)!;
  const saved = (name: string) => (field(name).secret ? "" : (field(name).value ?? ""));
  const current = (name: string) => draft[name] ?? saved(name);
  const set = (name: string, value: string) => {
    setDraft((d) => ({ ...d, [name]: value }));
    setChecked(null);
  };
  const resolved = (draft.AIOS_SPEAK_PROVIDER as SpeechState["provider"] | undefined) ?? data.provider;
  const changes = Object.fromEntries(Object.entries(draft).filter(([name, value]) => value.trim() && value.trim() !== saved(name)));
  const dirty = Object.keys(changes).length > 0;
  const replace = (state: SpeechState) => queryClient.setQueryData(["settings-speech"], state);

  const save = async () => {
    try {
      replace(await api<SpeechState>("PUT", "/api/settings/speech", { values: changes }));
      setDraft({});
      toast.success(t("speechSaved"));
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const check = async () => {
    setBusy(true);
    try {
      setChecked(await api<{ ok: boolean; detail: string }>("POST", "/api/settings/speech/check"));
    } catch (e) {
      setChecked({ ok: false, detail: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };
  // Plays a greeting with the voice picked in the dropdown (saved service and keys),
  // so the voice can be heard before it is saved.
  const listen = async (voice: string) => {
    setPlaying(true);
    const audio = unlockedPlayer(); // in the tap: iOS lets nothing play later otherwise
    try {
      const response = await fetch(`/api/settings/speech/sample?voice=${encodeURIComponent(voice)}`, {
        method: "POST",
        headers: { "X-Aios": "1" },
      });
      if (!response.ok) throw new Error((await response.text()) || response.statusText);
      const url = URL.createObjectURL(await response.blob());
      audio.src = url;
      audio.onended = () => URL.revokeObjectURL(url);
      await audio.play();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setPlaying(false);
    }
  };

  const source = (f: VoiceField) =>
    f.source === "variable" ? (
      <Badge variant="success">{t("sourceSet")}</Badge>
    ) : f.source === "environment" ? (
      <Badge variant="warning">{t("sourceEnvironment")}</Badge>
    ) : (
      <Badge variant="secondary">{t("sourceNotSet")}</Badge>
    );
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
          placeholder={f.secret ? (f.source === "variable" ? t("placeholderSet") : f.source === "environment" ? t("placeholderEnvironment") : placeholder) : placeholder}
          value={current(name)}
          onChange={(e) => set(name, e.target.value)}
        />
        {hint ? <Hint>{hint}</Hint> : null}
      </Label>
    );
  };

  return (
    <SectionCard title={t("speechTitle")} description={t("speechDescription")} dirty={dirty} onSave={() => void save()}>
      <Label>
        <span className="flex items-center gap-2">
          {t("service")} <code className="text-xs font-normal text-muted-foreground">AIOS_SPEAK_PROVIDER</code> {source(field("AIOS_SPEAK_PROVIDER"))}
        </span>
        <NativeSelect className="w-64" value={resolved} onChange={(e) => set("AIOS_SPEAK_PROVIDER", e.target.value)}>
          {SPEECH_PROVIDERS.map((p) => (
            <option key={p} value={p}>
              {p === "off" ? t("speechOff") : p === "openai" ? "OpenAI" : "Azure OpenAI"}
            </option>
          ))}
        </NativeSelect>
        <Hint>{resolved === "off" ? t("hintSpeechOff") : resolved === "openai" ? t("hintSpeechOpenai") : t("hintSpeechAzure")}</Hint>
      </Label>

      {resolved !== "off" ? (
        <Label>
          <span className="flex items-center gap-2">
            {t("speechVoiceLabel")} <code className="text-xs font-normal text-muted-foreground">AIOS_SPEAK_VOICE</code> {source(field("AIOS_SPEAK_VOICE"))}
          </span>
          <span className="flex flex-wrap items-center gap-2">
            <NativeSelect className="w-64" value={current("AIOS_SPEAK_VOICE") || data.voice} onChange={(e) => set("AIOS_SPEAK_VOICE", e.target.value)}>
              {data.voices.map((v) => (
                <option key={v} value={v}>
                  {v}
                </option>
              ))}
            </NativeSelect>
            <Button
              type="button"
              variant="outline"
              onClick={() => void listen(current("AIOS_SPEAK_VOICE") || data.voice)}
              disabled={playing || !data.available}
              title={data.available ? undefined : t("saveThenTest")}
            >
              {playing ? <Loader2 className="animate-spin" /> : <Volume2 />} {t("speechListen")}
            </Button>
          </span>
          <Hint>{t("speechVoiceHint")}</Hint>
        </Label>
      ) : null}

      {resolved === "openai" ? (
        <>
          {text("OPENAI_API_KEY", t("openaiKey"), "sk-…", t("speechSharedKeysHint"))}
          {text("AIOS_SPEAK_OPENAI_MODEL", t("model"), "gpt-4o-mini-tts", t("speechOpenaiModelHint"), "w-72 font-mono")}
        </>
      ) : null}

      {resolved === "azure" ? (
        <>
          {text("AZURE_OPENAI_ENDPOINT", t("endpoint"), "https://<resource>.openai.azure.com", t("speechSharedKeysHint"))}
          {text("AZURE_OPENAI_API_KEY", t("key"), t("keyPlaceholder"))}
          {text("AIOS_SPEAK_AZURE_DEPLOYMENT", t("ttsDeployment"), t("ttsDeploymentPlaceholder"), t("ttsDeploymentHint"), "w-72 font-mono")}
        </>
      ) : null}

      <div className="flex flex-wrap items-center gap-2">
        <Button variant="outline" onClick={check} disabled={busy || dirty || resolved === "off"} title={dirty ? t("saveFirst") : undefined}>
          {busy ? <Loader2 className="animate-spin" /> : <PlugZap />} {t("test")}
        </Button>
        {checked ? (
          <span className={cn("flex items-center gap-1.5 text-sm", checked.ok ? "text-success" : "text-destructive")}>
            {checked.ok ? <CheckCircle2 className="size-4" /> : <XCircle className="size-4" />} {checked.detail}
          </span>
        ) : (
          <span className="text-sm text-muted-foreground">{resolved === "off" ? t("speechOffNote") : dirty ? t("saveThenTest") : data.available ? t("ready") : t("notReady")}</span>
        )}
      </div>
    </SectionCard>
  );
}

// ─── Knowledge ──────────────────────────────────────────────────────────────

interface KnowledgeSettingsState {
  provider: "local" | "openai" | "azure" | "voyage";
  available: boolean;
  model: string;
  local_model: string;
  rerank: boolean;
  rerank_model: string;
  fields: VoiceField[];
  models: VoiceModel[];
}

const KNOWLEDGE_PROVIDERS: Record<KnowledgeSettingsState["provider"], string> = {
  local: "providerLocal",
  openai: "OpenAI",
  azure: "Azure OpenAI",
  voyage: "Voyage AI",
};

/** Settings → Knowledge: the embedding service, and when collections are indexed. */
export function KnowledgeSettingsPanel() {
  return (
    <div className="space-y-3">
      <KnowledgeEmbeddingCard />
      <Loaded>{(s) => <KnowledgeScheduleCard key={JSON.stringify(s.knowledge.value)} section={s.knowledge} />}</Loaded>
    </div>
  );
}

/** `knowledge` in aios.yaml: when changed files are indexed, and the largest file. */
function KnowledgeScheduleCard({ section }: { section: Section }) {
  const t = useT(settingsSectionsMessages);
  const save = useSave();
  const initial: Values = isPlain(section.value) ? section.value : {};
  const target = section.schema.$ref ? section.schema.$defs[String(section.schema.$ref).split("/").pop()!] : section.schema;
  const defaultCron = ((target.properties?.cron?.default as string[] | undefined) ?? []).join("\n");
  const defaultMb = String(target.properties?.max_file_mb?.default ?? "");
  const [cron, setCron] = useState(Array.isArray(initial.cron) ? (initial.cron as string[]).join("\n") : "");
  const [mb, setMb] = useState(initial.max_file_mb === undefined ? "" : String(initial.max_file_mb));
  const next: Values = {
    ...(cron.trim() ? { cron: cron.split("\n").map((c) => c.trim()).filter(Boolean) } : {}),
    ...(mb.trim() ? { max_file_mb: Number(mb) } : {}),
  };
  const dirty = JSON.stringify(next) !== JSON.stringify(initial);
  return (
    <SectionCard
      title={t("knowledgeScheduleTitle")}
      description={t("knowledgeScheduleDescription")}
      dirty={dirty}
      onSave={() => void save({ knowledge: Object.keys(next).length ? next : null })}
    >
      <Label>
        {t("knowledgeCron")}
        <Textarea rows={2} className="w-72 font-mono text-xs md:text-xs" placeholder={defaultCron} value={cron} onChange={(e) => setCron(e.target.value)} />
        <Hint>{t("knowledgeCronHint")}</Hint>
      </Label>
      <Label>
        {t("knowledgeMaxFile")}
        <Input type="number" min={1} max={500} className="w-32" placeholder={defaultMb} value={mb} onChange={(e) => setMb(e.target.value)} />
        <Hint>{t("knowledgeMaxFileHint")}</Hint>
      </Label>
    </SectionCard>
  );
}

/** Who turns passages into vectors for knowledge search. The keys are Voice's;
 * another model makes every collection index again by itself. */
function KnowledgeEmbeddingCard() {
  const queryClient = useQueryClient();
  const { data, error } = useQuery({
    queryKey: ["settings-knowledge"],
    queryFn: () => api<KnowledgeSettingsState>("GET", "/api/settings/knowledge"),
    refetchInterval: (q) => (q.state.data?.models.some((m) => m.state === "downloading") ? 2000 : false),
  });
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [checked, setChecked] = useState<{ ok: boolean; detail: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const t = useT(settingsSectionsMessages);
  const tc = useT(commonMessages);
  const ask = useConfirm();
  if (!data) return error ? <ErrorBox error={error} /> : <Loading />;
  const field = (name: string) => data.fields.find((f) => f.variable === name)!;
  const saved = (name: string) => (field(name).secret ? "" : (field(name).value ?? ""));
  const current = (name: string) => draft[name] ?? saved(name);
  const set = (name: string, value: string) => {
    setDraft((d) => ({ ...d, [name]: value }));
    setChecked(null);
  };
  const provider = (draft.AIOS_KNOWLEDGE_PROVIDER as KnowledgeSettingsState["provider"] | undefined) ?? data.provider;
  const localModel = current("AIOS_KNOWLEDGE_LOCAL_MODEL") || data.local_model;
  const rerank = draft.AIOS_KNOWLEDGE_RERANK !== undefined ? draft.AIOS_KNOWLEDGE_RERANK === "claude" : data.rerank;
  const changes = Object.fromEntries(Object.entries(draft).filter(([name, value]) => value.trim() && value.trim() !== saved(name)));
  const dirty = Object.keys(changes).length > 0;
  const replace = (state: KnowledgeSettingsState) => queryClient.setQueryData(["settings-knowledge"], state);
  const call = async (method: "PUT" | "POST" | "DELETE", url: string, body?: unknown) => {
    try {
      replace(await api<KnowledgeSettingsState>(method, url, body));
      return true;
    } catch (e) {
      toast.error((e as Error).message);
      return false;
    }
  };
  const save = async () => {
    if (await call("PUT", "/api/settings/knowledge", { values: changes })) {
      setDraft({});
      void queryClient.invalidateQueries({ queryKey: ["knowledge"] });
      toast.success(t("knowledgeSaved"));
    }
  };
  const check = async () => {
    setBusy(true);
    try {
      setChecked(await api<{ ok: boolean; detail: string }>("POST", "/api/settings/knowledge/check"));
    } catch (e) {
      setChecked({ ok: false, detail: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };
  const source = (f: VoiceField) =>
    f.source === "variable" ? (
      <Badge variant="success">{t("sourceSet")}</Badge>
    ) : f.source === "environment" ? (
      <Badge variant="warning">{t("sourceEnvironment")}</Badge>
    ) : (
      <Badge variant="secondary">{t("sourceNotSet")}</Badge>
    );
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
          placeholder={f.secret ? (f.source === "variable" ? t("placeholderSet") : f.source === "environment" ? t("placeholderEnvironment") : placeholder) : placeholder}
          value={current(name)}
          onChange={(e) => set(name, e.target.value)}
        />
        {hint ? <Hint>{hint}</Hint> : null}
      </Label>
    );
  };

  return (
    <SectionCard title={t("knowledgeTitle")} description={t("knowledgeDescription")} dirty={dirty} onSave={() => void save()}>
      <Label>
        <span className="flex items-center gap-2">
          {t("service")} <code className="text-xs font-normal text-muted-foreground">AIOS_KNOWLEDGE_PROVIDER</code> {source(field("AIOS_KNOWLEDGE_PROVIDER"))}
        </span>
        <NativeSelect className="w-64" value={provider} onChange={(e) => set("AIOS_KNOWLEDGE_PROVIDER", e.target.value)}>
          {(Object.keys(KNOWLEDGE_PROVIDERS) as KnowledgeSettingsState["provider"][]).map((p) => (
            <option key={p} value={p}>
              {p === "local" ? t("providerLocal") : KNOWLEDGE_PROVIDERS[p]}
            </option>
          ))}
        </NativeSelect>
        <Hint>
          {provider === "local"
            ? t("knowledgeHintLocal")
            : provider === "openai"
              ? t("knowledgeHintOpenai")
              : provider === "voyage"
                ? t("knowledgeHintVoyage")
                : t("knowledgeHintAzure")}
        </Hint>
      </Label>

      {provider === "local" ? (
        <div className="space-y-2">
          <div className="text-sm font-medium">{t("model")}</div>
          <div className="divide-y rounded-lg border">
            {data.models.map((m) => (
              <div key={m.name} className="flex flex-wrap items-center gap-3 px-3 py-2">
                <input type="radio" name="knowledge-model" aria-label={t("useModel", { name: m.name })} checked={localModel === m.name} onChange={() => set("AIOS_KNOWLEDGE_LOCAL_MODEL", m.name)} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 text-sm font-medium">
                    <span className="font-mono">{m.name}</span>
                    {m.state === "ready" ? <Badge variant="success">{t("downloaded")}</Badge> : m.state === "failed" ? <Badge variant="destructive">{t("failed")}</Badge> : null}
                  </div>
                  <div className="text-xs text-muted-foreground">
                    {t("modelSize", { note: m.note, size: m.size_mb >= 1000 ? `${(m.size_mb / 1000).toFixed(1)} GB` : `${m.size_mb} MB` })}
                    {m.state === "downloading" ? t("downloadingSoFar", { mb: m.downloaded_mb }) : ""}
                    {m.error ? ` · ${m.error}` : ""}
                  </div>
                </div>
                {m.state === "downloading" ? (
                  <Loader2 className="size-4 animate-spin text-muted-foreground" />
                ) : m.state === "ready" ? (
                  <Button size="sm" variant="outline" onClick={async () => (await ask({ title: t("deleteModel", { name: m.name }), action: tc("delete"), destructive: true })) && void call("DELETE", `/api/settings/knowledge/models/${m.name}`)}>
                    <Trash2 /> {tc("delete")}
                  </Button>
                ) : (
                  <Button size="sm" variant="outline" onClick={() => void call("POST", `/api/settings/knowledge/models/${m.name}`)}>
                    <Download /> {t("download")}
                  </Button>
                )}
              </div>
            ))}
          </div>
          <Hint>{t("knowledgeModelsHint")}</Hint>
        </div>
      ) : null}

      {provider === "openai" ? (
        <>
          {text("OPENAI_API_KEY", t("openaiKey"), "sk-…", t("openaiKeyHint"))}
          {text("AIOS_KNOWLEDGE_OPENAI_MODEL", t("model"), "text-embedding-3-small", t("knowledgeOpenaiModelHint"), "w-72 font-mono")}
        </>
      ) : null}

      {provider === "azure" ? (
        <>
          {text("AZURE_OPENAI_ENDPOINT", t("endpoint"), "https://<resource>.openai.azure.com", t("endpointHint"))}
          {text("AZURE_OPENAI_API_KEY", t("key"), t("keyPlaceholder"))}
          {text("AIOS_KNOWLEDGE_AZURE_DEPLOYMENT", t("deployment"), t("deploymentPlaceholder"), t("knowledgeDeploymentHint"), "w-72 font-mono")}
        </>
      ) : null}

      {provider === "voyage" ? (
        <>
          {text("VOYAGE_API_KEY", t("key"), "pa-…")}
          {text("AIOS_KNOWLEDGE_VOYAGE_MODEL", t("model"), "voyage-3.5", t("knowledgeVoyageModelHint"), "w-72 font-mono")}
        </>
      ) : null}

      <div className="flex flex-wrap items-center gap-2">
        <Button variant="outline" onClick={check} disabled={busy || dirty} title={dirty ? t("saveFirst") : undefined}>
          {busy ? <Loader2 className="animate-spin" /> : <PlugZap />} {t("test")}
        </Button>
        {checked ? (
          <span className={cn("flex items-center gap-1.5 text-sm", checked.ok ? "text-success" : "text-destructive")}>
            {checked.ok ? <CheckCircle2 className="size-4" /> : <XCircle className="size-4" />} {checked.detail}
          </span>
        ) : (
          <span className="text-sm text-muted-foreground">{dirty ? t("saveThenTest") : data.available ? t("ready") : t("notReady")}</span>
        )}
      </div>

      <div className="space-y-2 border-t pt-3">
        <label className="flex items-center gap-2 text-sm font-medium">
          <input
            type="checkbox"
            checked={rerank}
            onChange={(e) => set("AIOS_KNOWLEDGE_RERANK", e.target.checked ? "claude" : "off")}
          />
          {t("knowledgeRerank")} <code className="text-xs font-normal text-muted-foreground">AIOS_KNOWLEDGE_RERANK</code>
        </label>
        <Hint>{t("knowledgeRerankHint")}</Hint>
        {rerank ? text("AIOS_KNOWLEDGE_RERANK_MODEL", t("model"), "haiku", t("knowledgeRerankModelHint"), "w-72 font-mono") : null}
      </div>
    </SectionCard>
  );
}

// ─── Images ─────────────────────────────────────────────────────────────────

interface ImageModel extends VoiceModel {
  licence: string;
}
interface ImagesState {
  provider: "local" | "openai" | "azure" | "gemini";
  quality: "low" | "medium" | "high";
  available: boolean;
  local_model: string;
  local_engine: boolean;
  fields: VoiceField[];
  models: ImageModel[];
}

const IMAGE_QUALITIES = { low: "qualityLow", medium: "qualityMedium", high: "qualityHigh" } as const;
// Offered in the model fields; any other model the service knows can be typed.
const OPENAI_IMAGE_MODELS = ["gpt-image-2.6-flare", "gpt-image-2.6-sunburst"];
const GEMINI_IMAGE_MODELS = ["gemini-nano-banana-3", "gemini-3.1-flash-lite-image", "gemini-3-pro-image", "gemini-nano-banana-2.1"];

/** Settings → Images: who draws the pictures of create_image. The keys are Voice's. */
export function ImagesPanel() {
  const queryClient = useQueryClient();
  const { data, error } = useQuery({
    queryKey: ["settings-images"],
    queryFn: () => api<ImagesState>("GET", "/api/settings/images"),
    refetchInterval: (q) => (q.state.data?.models.some((m) => m.state === "downloading") ? 2000 : false),
  });
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [checked, setChecked] = useState<{ ok: boolean; detail: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const t = useT(settingsSectionsMessages);
  const tc = useT(commonMessages);
  const ask = useConfirm();
  if (!data) return error ? <ErrorBox error={error} /> : <Loading />;
  const field = (name: string) => data.fields.find((f) => f.variable === name)!;
  const saved = (name: string) => (field(name).secret ? "" : (field(name).value ?? ""));
  const current = (name: string) => draft[name] ?? saved(name);
  const set = (name: string, value: string) => {
    setDraft((d) => ({ ...d, [name]: value }));
    setChecked(null);
  };
  const localModel = current("AIOS_IMAGE_LOCAL_MODEL") || data.local_model;
  const replace = (state: ImagesState) => queryClient.setQueryData(["settings-images"], state);
  const download = async (name: string) => {
    try {
      replace(await api<ImagesState>("POST", `/api/settings/images/models/${name}`));
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const remove = async (name: string) => {
    if (!(await ask({ title: t("deleteModel", { name }), action: tc("delete"), destructive: true }))) return;
    try {
      replace(await api<ImagesState>("DELETE", `/api/settings/images/models/${name}`));
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const provider = (draft.AIOS_IMAGE_PROVIDER as ImagesState["provider"] | undefined) ?? data.provider;
  const quality = (draft.AIOS_IMAGE_QUALITY as ImagesState["quality"] | undefined) ?? data.quality;
  const changes = Object.fromEntries(Object.entries(draft).filter(([name, value]) => value.trim() && value.trim() !== saved(name)));
  const dirty = Object.keys(changes).length > 0;

  const save = async () => {
    try {
      queryClient.setQueryData(["settings-images"], await api<ImagesState>("PUT", "/api/settings/images", { values: changes }));
      // The keys are shared with Voice.
      void queryClient.invalidateQueries({ queryKey: ["settings-voice"] });
      setDraft({});
      toast.success(t("imagesSaved"));
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const check = async () => {
    setBusy(true);
    try {
      setChecked(await api<{ ok: boolean; detail: string }>("POST", "/api/settings/images/check"));
    } catch (e) {
      setChecked({ ok: false, detail: (e as Error).message });
    } finally {
      setBusy(false);
    }
  };

  const source = (f: VoiceField) =>
    f.source === "variable" ? (
      <Badge variant="success">{t("sourceSet")}</Badge>
    ) : f.source === "environment" ? (
      <Badge variant="warning">{t("sourceEnvironment")}</Badge>
    ) : (
      <Badge variant="secondary">{t("sourceNotSet")}</Badge>
    );
  const text = (name: string, label: string, placeholder: string, hint?: ReactNode, className = "font-mono", suggestions?: string[]) => {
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
          placeholder={f.secret ? (f.source === "variable" ? t("placeholderSet") : f.source === "environment" ? t("placeholderEnvironment") : placeholder) : placeholder}
          value={current(name)}
          onChange={(e) => set(name, e.target.value)}
          list={suggestions ? `${name}-options` : undefined}
        />
        {suggestions ? (
          <datalist id={`${name}-options`}>
            {suggestions.map((m) => (
              <option key={m} value={m} />
            ))}
          </datalist>
        ) : null}
        {hint ? <Hint>{hint}</Hint> : null}
      </Label>
    );
  };

  return (
    <SectionCard title={t("imagesTitle")} description={t("imagesDescription")} dirty={dirty} onSave={() => void save()}>
      <Label>
        <span className="flex items-center gap-2">
          {t("service")} <code className="text-xs font-normal text-muted-foreground">AIOS_IMAGE_PROVIDER</code> {source(field("AIOS_IMAGE_PROVIDER"))}
        </span>
        <NativeSelect className="w-64" value={provider} onChange={(e) => set("AIOS_IMAGE_PROVIDER", e.target.value)}>
          <option value="local">{t("providerLocal")}</option>
          <option value="openai">OpenAI (GPT Image)</option>
          <option value="azure">Azure OpenAI</option>
          <option value="gemini">Google Gemini (Nano Banana)</option>
        </NativeSelect>
        <Hint>
          {provider === "local"
            ? t("imagesHintLocal")
            : provider === "openai"
              ? t("imagesHintOpenai")
              : provider === "azure"
                ? t("imagesHintAzure")
                : t("imagesHintGemini")}
        </Hint>
      </Label>

      {provider === "local" ? (
        <div className="space-y-2">
          <div className="text-sm font-medium">{t("model")}</div>
          {data.local_engine ? null : <div className="rounded-md border border-warning/40 bg-warning/10 px-3 py-2 text-sm">{t("imagesNoEngine")}</div>}
          <div className="divide-y rounded-lg border">
            {data.models.map((m) => (
              <div key={m.name} className="flex flex-wrap items-center gap-3 px-3 py-2">
                <input type="radio" name="image-model" aria-label={t("useModel", { name: m.name })} checked={localModel === m.name} onChange={() => set("AIOS_IMAGE_LOCAL_MODEL", m.name)} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 text-sm font-medium">
                    <span className="font-mono">{m.name}</span>
                    {m.state === "ready" ? <Badge variant="success">{t("downloaded")}</Badge> : m.state === "failed" ? <Badge variant="destructive">{t("failed")}</Badge> : null}
                  </div>
                  <div className="text-xs text-muted-foreground">
                    {t("modelSize", { note: m.note, size: m.size_mb >= 1000 ? `${(m.size_mb / 1000).toFixed(1)} GB` : `${m.size_mb} MB` })}
                    {m.state === "downloading" ? t("downloadingSoFar", { mb: m.downloaded_mb }) : ""}
                    {m.error ? ` · ${m.error}` : ""}
                  </div>
                  <div className="text-xs text-muted-foreground">{t("imagesLicence", { licence: m.licence })}</div>
                </div>
                {m.state === "downloading" ? (
                  <Loader2 className="size-4 animate-spin text-muted-foreground" />
                ) : m.state === "ready" ? (
                  <Button size="sm" variant="outline" onClick={() => void remove(m.name)}>
                    <Trash2 /> {tc("delete")}
                  </Button>
                ) : (
                  <Button size="sm" variant="outline" onClick={() => void download(m.name)}>
                    <Download /> {t("download")}
                  </Button>
                )}
              </div>
            ))}
          </div>
          <Hint>{t("imagesModelsHint")}</Hint>
        </div>
      ) : provider === "openai" ? (
        <>
          {text("OPENAI_API_KEY", t("openaiKey"), "sk-…", `${t("openaiKeyHint")} ${t("imagesKeysShared")}`)}
          {text("AIOS_IMAGE_OPENAI_MODEL", t("model"), "gpt-image-2.6-flare", t("imagesOpenaiModelHint"), "w-72 font-mono", OPENAI_IMAGE_MODELS)}
        </>
      ) : provider === "gemini" ? (
        <>
          {text("GEMINI_API_KEY", t("geminiKey"), "AIza…", t("geminiKeyHint"))}
          {text("AIOS_IMAGE_GEMINI_MODEL", t("model"), "gemini-nano-banana-3", t("imagesGeminiModelHint"), "w-72 font-mono", GEMINI_IMAGE_MODELS)}
        </>
      ) : (
        <>
          {text("AZURE_OPENAI_ENDPOINT", t("endpoint"), "https://<resource>.openai.azure.com", `${t("endpointHint")} ${t("imagesKeysShared")}`)}
          {text("AZURE_OPENAI_API_KEY", t("key"), t("keyPlaceholder"))}
          {text("AIOS_IMAGE_AZURE_DEPLOYMENT", t("deployment"), t("imagesDeploymentPlaceholder"), t("imagesDeploymentHint"), "w-72 font-mono")}
        </>
      )}

      <Label>
        <span className="flex items-center gap-2">
          {t("imagesQuality")} <code className="text-xs font-normal text-muted-foreground">AIOS_IMAGE_QUALITY</code> {source(field("AIOS_IMAGE_QUALITY"))}
        </span>
        <NativeSelect className="w-64" value={quality} onChange={(e) => set("AIOS_IMAGE_QUALITY", e.target.value)}>
          {(Object.keys(IMAGE_QUALITIES) as ImagesState["quality"][]).map((q) => (
            <option key={q} value={q}>
              {t(IMAGE_QUALITIES[q])}
            </option>
          ))}
        </NativeSelect>
        <Hint>{t("imagesQualityHint")}</Hint>
      </Label>

      <div className="flex flex-wrap items-center gap-2">
        <Button variant="outline" onClick={check} disabled={busy || dirty} title={dirty ? t("saveFirst") : t("imagesTestHint")}>
          {busy ? <Loader2 className="animate-spin" /> : <PlugZap />} {t("test")}
        </Button>
        {checked ? (
          <span className={cn("flex items-center gap-1.5 text-sm", checked.ok ? "text-success" : "text-destructive")}>
            {checked.ok ? <CheckCircle2 className="size-4" /> : <XCircle className="size-4" />} {checked.detail}
          </span>
        ) : (
          <span className="text-sm text-muted-foreground">{dirty ? t("saveThenTest") : data.available ? t("ready") : t("notReady")}</span>
        )}
      </div>
      <Hint>{t("imagesTestHint")}</Hint>
    </SectionCard>
  );
}

// ─── Data permissions ────────────────────────────────────────────────────────────

const ACCESS: Record<string, SectionsKey> = { none: "accessNone", read: "accessRead", ask: "accessAsk", write: "accessWrite" };
const COLLECTION_HINT: Record<string, SectionsKey> = {
  users: "collectionUsers",
  groups: "collectionGroups",
  conversations: "collectionConversations",
  approvals: "collectionApprovals",
  memories: "collectionMemories",
  triggers: "collectionTriggers",
};

/** One setting per collection of stored data (`data:<name>`), as in aios.yaml: a
 * collection it does not name is No access for every agent. */
function DataSettings({ value, defaults, onChange }: { value: Record<string, string>; defaults: Record<string, string>; onChange: (v: Record<string, string>) => void }) {
  const t = useT(settingsSectionsMessages);
  return (
    <div className="space-y-2">
      <div className="text-sm font-medium">{t("data")}</div>
      <Hint>{t("dataHint")}</Hint>
      <div className="divide-y rounded-lg border">
        {Object.keys(defaults).map((name) => (
          <div key={name} className="flex flex-wrap items-center gap-3 px-3 py-2">
            <div className="min-w-0 flex-1">
              <div className="text-sm font-medium">{name}</div>
              <div className="text-xs text-muted-foreground">{COLLECTION_HINT[name] ? t(COLLECTION_HINT[name]) : ""}</div>
            </div>
            <NativeSelect
              aria-label={t("dataAccessTo", { name })}
              className="w-auto min-w-44"
              value={value[name] && value[name] !== "none" ? value[name] : ""}
              onChange={(e) => {
                const next = { ...value };
                if (e.target.value) next[name] = e.target.value;
                else delete next[name];
                onChange(next);
              }}
            >
              <option value="">{t(ACCESS.none)}</option>
              {Object.entries(ACCESS)
                .filter(([k]) => k !== "none")
                .map(([k, label]) => (
                  <option key={k} value={k}>
                    {t(label)}
                  </option>
                ))}
            </NativeSelect>
          </div>
        ))}
      </div>
    </div>
  );
}
