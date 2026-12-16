import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, Play, Save } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { formatSchedule, parseSchedule, ScheduleFields } from "@/components/store-updates-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { memoryConsolidationMessages } from "@/i18n/messages/memory-consolidation";
import { api, type MemoryConsolidationSettings, type MemoryConsolidationStatus, type SettingsSections } from "@/lib/api";
import { useUnsaved } from "@/lib/router";
import { when } from "@/lib/utils";
import { OutcomeBadge } from "@/pages/memory-consolidation-panel";

// Memory consolidation: `memory_consolidation` in aios.yaml, saved like any other
// section (a commit, applied at once), plus its state from /api/memory-consolidation/status.

const DEFAULTS = { cron: ["0 3 * * *"], max_input_chars: 40000, first_pass_days: 7, keep_days: 30 };

type Numbers = { max_input_chars: string; first_pass_days: string; keep_days: string };
type Text = keyof (typeof memoryConsolidationMessages)["en"];

const FIELDS: { key: keyof Numbers; label: Text; hint: Text; unit: Text; min: number }[] = [
  { key: "max_input_chars", label: "maxInput", hint: "maxInputHint", unit: "characters", min: 2000 },
  { key: "first_pass_days", label: "firstPassDays", hint: "firstPassDaysHint", unit: "days", min: 1 },
  { key: "keep_days", label: "keepDays", hint: "keepDaysHint", unit: "days", min: 1 },
];

export function MemoryConsolidationCard() {
  const sections = useQuery({ queryKey: ["settings-sections"], queryFn: () => api<SettingsSections>("GET", "/api/settings/sections") });
  const status = useQuery({
    queryKey: ["memory-consolidation-status"],
    queryFn: () => api<MemoryConsolidationStatus>("GET", "/api/memory-consolidation/status"),
    refetchInterval: (query) => (query.state.data?.running ? 3000 : false),
  });
  const saved = (sections.data?.sections.memory_consolidation?.value ?? {}) as MemoryConsolidationSettings;
  if (!sections.data || !status.data) return null;
  return <Form key={JSON.stringify(saved)} saved={saved} status={status.data} />;
}

function Form({ saved, status }: { saved: MemoryConsolidationSettings; status: MemoryConsolidationStatus }) {
  const t = useT(memoryConsolidationMessages);
  const common = useT(commonMessages);
  const queryClient = useQueryClient();
  const [enabled, setEnabled] = useState(saved.enabled ?? false);
  const [schedule, setSchedule] = useState(() => parseSchedule(saved.cron ?? DEFAULTS.cron));
  const [numbers, setNumbers] = useState<Numbers>(() => ({
    max_input_chars: String(saved.max_input_chars ?? DEFAULTS.max_input_chars),
    first_pass_days: String(saved.first_pass_days ?? DEFAULTS.first_pass_days),
    keep_days: String(saved.keep_days ?? DEFAULTS.keep_days),
  }));
  const cron = formatSchedule(schedule);
  const parsed = Object.fromEntries(FIELDS.map(({ key }) => [key, Number(numbers[key])])) as Record<keyof Numbers, number>;
  const invalid = FIELDS.filter(({ key, min }) => !(Number.isInteger(parsed[key]) && parsed[key] >= min));
  const value: MemoryConsolidationSettings = { ...saved, enabled, cron, ...parsed };
  const before: MemoryConsolidationSettings = {
    ...saved,
    enabled: saved.enabled ?? false,
    cron: saved.cron ?? DEFAULTS.cron,
    max_input_chars: saved.max_input_chars ?? DEFAULTS.max_input_chars,
    first_pass_days: saved.first_pass_days ?? DEFAULTS.first_pass_days,
    keep_days: saved.keep_days ?? DEFAULTS.keep_days,
  };
  const dirty = JSON.stringify(value) !== JSON.stringify(before);
  useUnsaved(dirty);
  const save = useMutation({
    mutationFn: () => api("PUT", "/api/settings/sections/memory_consolidation", { value }),
    onSuccess: () => {
      toast.success(t("savedCommitted"));
      void queryClient.invalidateQueries({ queryKey: ["settings-sections"] });
      void queryClient.invalidateQueries({ queryKey: ["memory-consolidation-status"] });
    },
    onError: (e) => toast.error(e.message),
  });
  const run = useMutation({
    mutationFn: () => api<MemoryConsolidationStatus>("POST", "/api/memory-consolidation/run"),
    onSuccess: (s) => {
      queryClient.setQueryData(["memory-consolidation-status"], s);
      toast.success(t("started"));
    },
    onError: (e) => toast.error(e.message),
  });
  return (
    <Card className="space-y-4 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex-1">
          <div className="font-medium">{t("title")}</div>
          <p className="text-sm text-muted-foreground">{t("description")}</p>
        </div>
        <Button size="sm" variant="outline" onClick={() => run.mutate()} disabled={dirty || status.running || run.isPending} title={dirty ? t("saveFirst") : undefined}>
          {status.running || run.isPending ? <Loader2 className="animate-spin" /> : <Play />} {t("runNow")}
        </Button>
        <Button size="sm" onClick={() => save.mutate()} disabled={!dirty || cron.length === 0 || invalid.length > 0 || save.isPending}>
          <Save /> {common("save")}
        </Button>
      </div>

      <div className="space-y-2 rounded-lg border p-3 text-sm">
        <p className={status.last_run_at ? undefined : "text-muted-foreground"}>
          {status.last_run_at ? t("lastRun", { when: when(status.last_run_at) }) : t("notRunYet")}
        </p>
        <div className="flex flex-wrap gap-2">
          {status.running ? <Badge variant="warning">{t("running")}</Badge> : null}
          {status.enabled && status.next_run_at ? <Badge variant="secondary">{t("next", { when: when(status.next_run_at) })}</Badge> : <Badge variant="outline">{t("notScheduled")}</Badge>}
        </div>
      </div>

      <label className="flex items-center gap-2 text-sm">
        <Switch checked={enabled} onCheckedChange={setEnabled} aria-label={t("onSchedule")} /> {t("onSchedule")}
      </label>
      <ScheduleFields schedule={schedule} onChange={setSchedule} />

      <div className="divide-y rounded-lg border">
        {FIELDS.map(({ key, label, hint, unit, min }) => (
          <div key={key} className="flex flex-wrap items-center gap-3 p-3 sm:flex-nowrap">
            <div className="min-w-0 flex-1">
              <div className="text-sm font-medium">{t(label)}</div>
              <p className="text-xs text-muted-foreground">{t(hint)}</p>
            </div>
            <div className="flex items-center gap-2 text-sm">
              <Input
                className="w-28"
                type="number"
                min={min}
                inputMode="numeric"
                aria-label={t(label)}
                aria-invalid={invalid.some((f) => f.key === key) || undefined}
                value={numbers[key]}
                onChange={(e) => setNumbers({ ...numbers, [key]: e.target.value })}
              />
              <span className="text-muted-foreground">{t(unit)}</span>
            </div>
          </div>
        ))}
      </div>

      <div className="space-y-2">
        <div className="text-sm font-medium">{t("users")}</div>
        <div className="divide-y rounded-lg border text-sm">
          {status.users.map((u) => (
            <div key={u.user_id} className="flex flex-wrap items-center gap-x-3 gap-y-1 px-3 py-2">
              <span className="min-w-0 flex-1 truncate font-medium">{u.name}</span>
              {u.auto_apply ? <Badge variant="outline">{t("autoApply")}</Badge> : null}
              {u.last ? (
                <>
                  <OutcomeBadge outcome={u.last.outcome} />
                  <span className="text-muted-foreground">{when(u.last.started_at)}</span>
                  {Object.entries(u.changes).map(([s, n]) => (
                    <span key={s} className="tabular-nums text-muted-foreground">
                      {n} {t(`status${s[0].toUpperCase()}${s.slice(1)}` as Text)}
                    </span>
                  ))}
                  {u.last.cost_usd ? <span className="tabular-nums text-muted-foreground">${u.last.cost_usd.toFixed(2)}</span> : null}
                </>
              ) : (
                <span className="text-muted-foreground">{t("noPass")}</span>
              )}
            </div>
          ))}
        </div>
      </div>
    </Card>
  );
}
