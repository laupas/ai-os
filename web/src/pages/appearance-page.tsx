import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ChannelChoice } from "@/components/channel-choice";
import { Switch } from "@/components/ui/switch";
import { Check, Monitor, Moon, Sun } from "lucide-react";
import type { ReactNode } from "react";
import { ErrorBox, Page, PageHeader } from "@/components/page";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useT } from "@/i18n/i18n";
import { isLanguage, LANGUAGES, nativeName, SOURCE } from "@/i18n/languages";
import { appearancePageMessages } from "@/i18n/messages/appearance-page";
import { memoryConsolidationMessages } from "@/i18n/messages/memory-consolidation";
import { api } from "@/lib/api";
import { channelLabel } from "@/lib/channel-label";
import { saveMyLanguage } from "@/lib/language";
import { THEMES, useAccent, useTheme, type Theme } from "@/lib/theme";
import { useMe } from "@/lib/use-me";
import { cn } from "@/lib/utils";

const MODES: { value: Theme; label: "modeSystem" | "modeLight" | "modeDark"; icon: typeof Sun }[] = [
  { value: "system", label: "modeSystem", icon: Monitor },
  { value: "light", label: "modeLight", icon: Sun },
  { value: "dark", label: "modeDark", icon: Moon },
];

/** The caller's own settings: how the console looks (light or dark, the colour theme),
 * the language, and where ai-os reaches them. Open to everyone, kept with their account
 * (see lib/theme.ts and lib/language.ts). */
export function AppearancePage() {
  const t = useT(appearancePageMessages);
  const [mode, setMode] = useTheme();
  const [accent, setAccent] = useAccent();
  return (
    <Page className="max-w-3xl">
      <PageHeader title={t("title")} description={t("description")} />
      <LanguageCard />
      <ReachCard />
      <MemoryAutoApplyCard />
      <Card>
        <CardHeader>
          <CardTitle>{t("mode")}</CardTitle>
        </CardHeader>
        <CardContent>
          <div role="radiogroup" aria-label={t("mode")} className="grid grid-cols-3 gap-2">
            {MODES.map(({ value, label, icon: Icon }) => (
              <button
                key={value}
                role="radio"
                aria-checked={mode === value}
                onClick={() => setMode(value)}
                className={cn(
                  "flex min-h-20 flex-col items-center justify-center gap-2 rounded-xl border p-3 text-center text-sm font-medium transition-colors hover:bg-accent/50",
                  mode === value && "border-primary bg-primary/5 text-primary ring-2 ring-primary/30",
                )}
              >
                <Icon className="size-5" />
                {t(label)}
              </button>
            ))}
          </div>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>{t("colour")}</CardTitle>
          <CardDescription>{t("colourDescription")}</CardDescription>
        </CardHeader>
        <CardContent>
          <div role="radiogroup" aria-label={t("colour")} className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {THEMES.map(({ id, label }) => (
              // The theme's own class: inside this button, the colours are that theme's.
              <button
                key={id}
                role="radio"
                aria-checked={accent === id}
                onClick={() => setAccent(id)}
                className={cn(
                  `theme-${id}`,
                  "rounded-xl border p-2 text-left transition-colors hover:bg-accent/40",
                  accent === id && "border-primary ring-2 ring-primary/40",
                )}
              >
                <Preview />
                <span className="flex items-center gap-2 px-1 pt-2 pb-0.5 text-sm font-medium">
                  <span className="size-3 rounded-full bg-primary" />
                  <span className="flex-1">{label}</span>
                  {accent === id ? <Check className="size-4 text-primary" /> : null}
                </span>
              </button>
            ))}
          </div>
        </CardContent>
      </Card>
    </Page>
  );
}

/** The caller's own language, or the installation's. Each language is named in
 * itself, as someone who does not read the current one would look for it. */
function LanguageCard() {
  const t = useT(appearancePageMessages);
  const me = useMe();
  const queryClient = useQueryClient();
  const own = me.data?.own_language ?? null;
  const fallback = isLanguage(me.data?.default_language) ? me.data.default_language : SOURCE;
  const choose = async (next: string | null) => {
    if (next !== null && !isLanguage(next)) return;
    if (await saveMyLanguage(next, fallback)) await queryClient.invalidateQueries({ queryKey: ["me"] });
  };
  const options: { value: string | null; label: string }[] = [
    { value: null, label: t("followDefault", { language: nativeName(fallback) }) },
    ...LANGUAGES.map((l) => ({ value: l.code, label: l.label })),
  ];
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("language")}</CardTitle>
        <CardDescription>{t("languageDescription")}</CardDescription>
      </CardHeader>
      <CardContent>
        <div role="radiogroup" aria-label={t("language")} className="grid grid-cols-2 gap-2 sm:grid-cols-3">
          {options.map(({ value, label }) => (
            <button
              key={value ?? "default"}
              role="radio"
              lang={value ?? undefined}
              aria-checked={own === value}
              onClick={() => void choose(value)}
              className={cn(
                "flex min-h-12 items-center justify-between gap-2 rounded-xl border px-3 py-2 text-left text-sm font-medium transition-colors hover:bg-accent/50",
                own === value && "border-primary bg-primary/5 text-primary ring-2 ring-primary/30",
              )}
            >
              <span>{label}</span>
              {own === value ? <Check className="size-4 shrink-0" /> : null}
            </button>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

interface Reach {
  runs: string[] | null;
  questions: string[] | null;
  system: string[] | null;
  /** The one way a message goes out on when its sender names none; null: the first. */
  messages: string[] | null;
  /** The chat channels ai-os can start a conversation with them on now. */
  channels: string[];
  console: boolean;
  /** The ways a message can reach them now (Signal, mail, ...). */
  ways: string[];
  owner: boolean;
}

type ReachChoice = Pick<Reach, "runs" | "questions" | "system" | "messages">;

/** Where ai-os reaches them with what they did not start (`/api/me/reach`): per
 * kind of conversation every channel or only the ones ticked (the console always has
 * them), and the one way a message goes out on. */
function ReachCard() {
  const t = useT(appearancePageMessages);
  const queryClient = useQueryClient();
  const { data, error } = useQuery({ queryKey: ["me", "reach"], queryFn: () => api<Reach>("GET", "/api/me/reach") });
  const save = useMutation({
    mutationFn: (next: ReachChoice) => api<Reach>("PUT", "/api/me/reach", next),
    onSuccess: (saved) => queryClient.setQueryData(["me", "reach"], saved),
    onError: (e) => toast.error(e.message),
  });
  if (!data) return error ? <ErrorBox error={error} /> : null;
  const current: ReachChoice = { runs: data.runs, questions: data.questions, system: data.system, messages: data.messages };
  const labels = { every: t("reachEvery"), chosen: t("reachChoose"), none: t("reachConsoleOnly") };
  const kinds = [
    { key: "runs", title: t("reachRuns"), hint: t("reachRunsHint") },
    { key: "questions", title: t("reachQuestions"), hint: t("reachQuestionsHint") },
    ...(data.owner ? [{ key: "system", title: t("reachSystem"), hint: t("reachSystemHint") }] : []),
  ] as { key: "runs" | "questions" | "system"; title: string; hint: string }[];
  const chats = data.channels.length > 0 || kinds.some(({ key }) => data[key] !== null);
  const ways = [...new Set([...data.ways, ...(data.messages ?? [])])];
  const way = data.messages?.[0] ?? null;
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("reach")}</CardTitle>
        <CardDescription>{t("reachDescription")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        {chats ? (
          kinds.map(({ key, title, hint }) => (
            <Section key={key} title={title} hint={hint}>
              <ChannelChoice
                value={data[key]}
                channels={data.channels}
                labels={labels}
                onChange={(next) => save.mutate({ ...current, [key]: next })}
              />
            </Section>
          ))
        ) : (
          <p className="text-sm text-muted-foreground">{t("reachNoChannels")}</p>
        )}
        {ways.length ? (
          <Section title={t("reachMessages")} hint={t("reachMessagesHint")}>
            <div role="radiogroup" aria-label={t("reachMessages")} className="grid gap-2 sm:grid-cols-2">
              {[null, ...ways].map((name) => (
                <button
                  key={name ?? "first"}
                  type="button"
                  role="radio"
                  aria-checked={way === name}
                  onClick={() => save.mutate({ ...current, messages: name ? [name] : null })}
                  className={cn(
                    "flex min-h-10 items-center rounded-xl border px-3 py-2 text-left text-sm font-medium transition-colors hover:bg-accent/50",
                    way === name && "border-primary bg-primary/5 text-primary ring-2 ring-primary/30",
                  )}
                >
                  {name ? channelLabel(name) : t("reachMessagesFirst")}
                </button>
              ))}
            </div>
          </Section>
        ) : null}
        {chats ? <p className="text-xs text-muted-foreground">{t("reachFallback")}</p> : null}
      </CardContent>
    </Card>
  );
}

function Section({ title, hint, children }: { title: string; hint: string; children: ReactNode }) {
  return (
    <div className="space-y-2">
      <div>
        <div className="text-sm font-medium">{title}</div>
        <p className="text-xs text-muted-foreground">{hint}</p>
      </div>
      {children}
    </div>
  );
}

/** A tiny console: the sidebar with the current page, a message, a switch and a button. */
function Preview() {
  const t = useT(appearancePageMessages);
  return (
    <span aria-hidden="true" className="flex h-20 overflow-hidden rounded-lg border bg-background">
      <span className="flex w-9 flex-col gap-1 border-r bg-muted/50 p-1.5">
        <span className="h-1.5 rounded-full bg-primary/25" />
        <span className="h-1.5 rounded-full bg-muted-foreground/20" />
        <span className="h-1.5 rounded-full bg-muted-foreground/20" />
        <span className="h-1.5 rounded-full bg-muted-foreground/20" />
      </span>
      <span className="flex flex-1 flex-col justify-between p-2">
        <span className="ml-auto h-2.5 w-14 rounded-full bg-bubble" />
        <span className="h-1.5 w-16 rounded-full bg-muted-foreground/25" />
        <span className="flex items-center justify-end gap-1.5">
          <span className="flex h-3 w-5 items-center justify-end rounded-full bg-primary px-0.5">
            <span className="size-2 rounded-full bg-primary-foreground" />
          </span>
          <span className="rounded-md bg-primary px-1.5 text-[9px] leading-4 font-medium text-primary-foreground">{t("previewSave")}</span>
        </span>
      </span>
    </span>
  );
}

/** Whether memory consolidation may change their own memories without asking first
 * (`/api/me/memory-consolidation`). Shared memories are asked either way. */
function MemoryAutoApplyCard() {
  const t = useT(memoryConsolidationMessages);
  const queryClient = useQueryClient();
  const { data, error } = useQuery({
    queryKey: ["me", "memory-consolidation"],
    queryFn: () => api<{ auto_apply: boolean }>("GET", "/api/me/memory-consolidation"),
  });
  const save = useMutation({
    mutationFn: (auto_apply: boolean) => api<{ auto_apply: boolean }>("PUT", "/api/me/memory-consolidation", { auto_apply }),
    onSuccess: (saved) => queryClient.setQueryData(["me", "memory-consolidation"], saved),
    onError: (e) => toast.error(e.message),
  });
  if (!data) return error ? <ErrorBox error={error} /> : null;
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("optInTitle")}</CardTitle>
        <CardDescription>{t("optInDescription")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-2">
        <label className="flex items-center gap-2 text-sm">
          <Switch checked={data.auto_apply} disabled={save.isPending} onCheckedChange={(on) => save.mutate(on)} aria-label={t("optInLabel")} />
          {t("optInLabel")}
        </label>
        <p className="text-xs text-muted-foreground">{t("optInHint")}</p>
      </CardContent>
    </Card>
  );
}
