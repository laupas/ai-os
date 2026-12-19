import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Save, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { formatSchedule, parseSchedule, ScheduleFields } from "@/components/store-updates-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { tr, useT } from "@/i18n/i18n";
import { cleanupCardMessages } from "@/i18n/messages/cleanup-card";
import { commonMessages } from "@/i18n/messages/common";
import { api, type CleanupKind, type CleanupSettings, type CleanupStatus, type SettingsSections } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { useUnsaved } from "@/lib/router";
import { when } from "@/lib/utils";

// The data cleanup: `cleanup` in aios.yaml, saved like any other section (a commit,
// applied at once), plus its state from /api/cleanup.

const DEFAULT_CRON = ["30 3 * * *"];

type Text = keyof (typeof cleanupCardMessages)["en"];

/** The kinds in the order the job cleans them, as the console names them (message keys). */
const KINDS: { key: CleanupKind; label: Text; hint: Text }[] = [
  { key: "conversations", label: "conversations", hint: "conversationsHint" },
  { key: "messages", label: "messages", hint: "messagesHint" },
  { key: "workflow_runs", label: "workflowRuns", hint: "workflowRunsHint" },
  { key: "trigger_runs", label: "triggerRuns", hint: "triggerRunsHint" },
  { key: "goals", label: "goals", hint: "goalsHint" },
  { key: "approvals", label: "approvals", hint: "approvalsHint" },
  { key: "transcripts", label: "transcripts", hint: "transcriptsHint" },
  { key: "usage", label: "usage", hint: "usageHint" },
  { key: "audit", label: "audit", hint: "auditHint" },
];

type Days = Record<CleanupKind, string>;

export function CleanupCard() {
  const sections = useQuery({ queryKey: ["settings-sections"], queryFn: () => api<SettingsSections>("GET", "/api/settings/sections") });
  const status = useQuery({ queryKey: ["cleanup"], queryFn: () => api<CleanupStatus>("GET", "/api/cleanup") });
  const saved = (sections.data?.sections.cleanup?.value ?? {}) as CleanupSettings;
  if (!sections.data || !status.data) return null;
  return <Form key={JSON.stringify(saved)} saved={saved} status={status.data} />;
}

function Form({ saved, status }: { saved: CleanupSettings; status: CleanupStatus }) {
  const t = useT(cleanupCardMessages);
  const common = useT(commonMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const [enabled, setEnabled] = useState(saved.enabled ?? false);
  const [schedule, setSchedule] = useState(() => parseSchedule(saved.cron ?? DEFAULT_CRON));
  const [days, setDays] = useState<Days>(() => Object.fromEntries(KINDS.map(({ key }) => [key, saved[key] ? String(saved[key]) : ""])) as Days);
  const cron = formatSchedule(schedule);
  const numbers = Object.fromEntries(KINDS.map(({ key }) => [key, days[key].trim() ? Number(days[key]) : null])) as Record<CleanupKind, number | null>;
  const invalid = KINDS.filter(({ key }) => numbers[key] !== null && !(Number.isInteger(numbers[key]) && (numbers[key] as number) >= 1));
  const value: CleanupSettings = { enabled, cron, ...numbers };
  const before: CleanupSettings = {
    enabled: saved.enabled ?? false,
    cron: saved.cron ?? DEFAULT_CRON,
    ...(Object.fromEntries(KINDS.map(({ key }) => [key, saved[key] ?? null])) as Record<CleanupKind, number | null>),
  };
  const dirty = JSON.stringify(value) !== JSON.stringify(before);
  useUnsaved(dirty);
  const save = useMutation({
    mutationFn: () => api("PUT", "/api/settings/sections/cleanup", { value }),
    onSuccess: () => {
      toast.success(t("savedCommitted"));
      void queryClient.invalidateQueries({ queryKey: ["settings-sections"] });
      void queryClient.invalidateQueries({ queryKey: ["cleanup"] });
    },
    onError: (e) => toast.error(e.message),
  });
  const run = useMutation({
    mutationFn: () => api<CleanupStatus>("POST", "/api/cleanup/run"),
    onSuccess: (s) => {
      queryClient.setQueryData(["cleanup"], s);
      const errors = Object.entries(s.last?.errors ?? {});
      if (errors.length) toast.error(errors.map(([k, e]) => `${labelOf(k)}: ${e}`).join("; "));
      else toast.success(summary(s.last?.removed ?? {}) || t("nothingOldToast"));
    },
    onError: (e) => toast.error(e.message),
  });
  const active = KINDS.filter(({ key }) => status.days[key]);
  const runNow = async () => {
    const list = active.map(({ key, label }) => t("olderThan", { label: t(label), count: status.days[key] })).join(", ");
    if (await confirm({ title: t("confirmTitle"), body: t("confirmBody", { list }), action: common("delete"), destructive: true }))
      run.mutate();
  };
  const last = status.last;
  return (
    <Card className="space-y-4 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex-1">
          <div className="font-medium">{t("title")}</div>
          <p className="text-sm text-muted-foreground">{t("description")}</p>
        </div>
        <Button size="sm" variant="outline" onClick={runNow} disabled={dirty || active.length === 0 || run.isPending} title={dirty ? t("saveFirst") : undefined}>
          {run.isPending ? <Loader2 className="animate-spin" /> : <Trash2 />} {t("runNow")}
        </Button>
        <Button size="sm" onClick={() => save.mutate()} disabled={!dirty || cron.length === 0 || invalid.length > 0 || save.isPending}>
          <Save /> {common("save")}
        </Button>
      </div>

      <div className="space-y-2 rounded-lg border p-3 text-sm">
        {last ? (
          <p>{t("lastRun", { when: when(last.ran_at), result: summary(last.removed) || t("nothingOld") })}</p>
        ) : (
          <p className="text-muted-foreground">{t("notRunYet")}</p>
        )}
        {Object.entries(last?.errors ?? {}).map(([key, error]) => (
          <p key={key} className="text-destructive">
            {labelOf(key)}: {error}
          </p>
        ))}
        <div className="flex flex-wrap gap-2">
          {status.enabled && status.next_run_at ? <Badge variant="secondary">{t("next", { when: when(status.next_run_at) })}</Badge> : <Badge variant="outline">{t("notScheduled")}</Badge>}
        </div>
      </div>

      <label className="flex items-center gap-2 text-sm">
        <Switch checked={enabled} onCheckedChange={setEnabled} aria-label={t("onSchedule")} /> {t("onSchedule")}
      </label>
      <ScheduleFields schedule={schedule} onChange={setSchedule} />

      <div className="divide-y rounded-lg border">
        {KINDS.map(({ key, label, hint }) => (
          <div key={key} className="flex flex-wrap items-center gap-3 p-3 sm:flex-nowrap">
            <div className="min-w-0 flex-1">
              <div className="text-sm font-medium">{t(label)}</div>
              <p className="text-xs text-muted-foreground">{t(hint)}</p>
            </div>
            <div className="flex items-center gap-2 text-sm">
              <Input
                className="w-24"
                type="number"
                min={1}
                inputMode="numeric"
                placeholder={t("keep")}
                aria-label={t("daysToKeep", { label: t(label) })}
                aria-invalid={invalid.some((k) => k.key === key) || undefined}
                value={days[key]}
                onChange={(e) => setDays({ ...days, [key]: e.target.value })}
              />
              <span className="text-muted-foreground">{t("days")}</span>
            </div>
          </div>
        ))}
      </div>
    </Card>
  );
}

function labelOf(key: string) {
  const label = KINDS.find((k) => k.key === key)?.label;
  return label ? tr(cleanupCardMessages)(label) : key;
}

/** "3 Chats, Usage statistics cleaned": what a run deleted, without the kinds that found nothing. */
function summary(removed: Partial<Record<string, number | null>>) {
  const t = tr(cleanupCardMessages);
  return Object.entries(removed)
    .filter(([, n]) => n !== 0)
    .map(([key, n]) =>
      n === null || n === undefined
        ? t("cleaned", { label: labelOf(key) })
        : t("deleted", { count: n, label: labelOf(key), kind: labelOf(key).toLowerCase() }),
    )
    .join(", ");
}
