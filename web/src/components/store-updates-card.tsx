import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, RefreshCw, Save } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CollapsibleCard } from "@/components/collapsible-card";
import { CheckRow } from "@/components/ui/checkbox";
import { Hint, Input, Label, NativeSelect } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { locale, tr, useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { saveBarMessages } from "@/i18n/messages/save-bar";
import { storeUpdatesCardMessages } from "@/i18n/messages/store-updates-card";
import { api, type SettingsSections, type StoreUpdateOutcome, type StoreUpdatesSettings, type StoreUpdatesStatus } from "@/lib/api";
import { useUnsaved } from "@/lib/router";
import { when } from "@/lib/utils";

// The scheduled Store check: `store_updates` in aios.yaml, saved like any other
// section (a commit, applied at once), plus its state from /api/store/updates.

const DEFAULT_CRON = ["0 6 * * *"];
/** The days of the week from Sunday (0), named in the console's language when shown. */
const dayNames = () => [0, 1, 2, 3, 4, 5, 6].map((d) => new Intl.DateTimeFormat(locale(), { weekday: "long" }).format(new Date(2024, 0, 7 + d)));

type Repeat = "daily" | "weekly" | "hours" | "custom";
export interface Schedule {
  repeat: Repeat;
  time: string; // HH:MM, daily and weekly
  day: number; // 0-6, weekly
  hours: number; // every N hours
  custom: string; // cron expressions, one per line
}

const pad = (n: number) => String(n).padStart(2, "0");

/** A schedule the simple controls can show, or `custom` for anything else. */
export function parseSchedule(cron: string[]): Schedule {
  const base: Schedule = { repeat: "custom", time: "06:00", day: 1, hours: 6, custom: cron.join("\n") };
  if (cron.length !== 1) return base;
  const [m, h, dom, mon, dow] = cron[0].trim().split(/\s+/);
  const num = (x: string | undefined) => (x !== undefined && /^\d+$/.test(x) ? Number(x) : null);
  if (dom !== "*" || mon !== "*") return base;
  const every = /^\*\/(\d+)$/.exec(h ?? "");
  if (num(m) === 0 && every && dow === "*") return { ...base, repeat: "hours", hours: Number(every[1]) };
  const [mm, hh] = [num(m), num(h)];
  if (mm === null || hh === null || mm > 59 || hh > 23) return base;
  const time = `${pad(hh)}:${pad(mm)}`;
  if (dow === "*") return { ...base, repeat: "daily", time };
  const d = num(dow);
  return d !== null && d <= 6 ? { ...base, repeat: "weekly", time, day: d } : base;
}

export function formatSchedule(s: Schedule): string[] {
  const [hh, mm] = s.time.split(":").map(Number);
  switch (s.repeat) {
    case "daily":
      return [`${mm} ${hh} * * *`];
    case "weekly":
      return [`${mm} ${hh} * * ${s.day}`];
    case "hours":
      return [`0 */${s.hours} * * *`];
    case "custom":
      return s.custom.split("\n").map((l) => l.trim()).filter(Boolean);
  }
}

export function StoreUpdatesCard() {
  const sections = useQuery({ queryKey: ["settings-sections"], queryFn: () => api<SettingsSections>("GET", "/api/settings/sections") });
  const status = useQuery({ queryKey: ["store", "updates"], queryFn: () => api<StoreUpdatesStatus>("GET", "/api/store/updates") });
  const saved = (sections.data?.sections.store_updates?.value ?? {}) as StoreUpdatesSettings;
  if (!sections.data || !status.data) return null;
  return <Form key={JSON.stringify(saved)} saved={saved} status={status.data} />;
}

function Form({ saved, status }: { saved: StoreUpdatesSettings; status: StoreUpdatesStatus }) {
  const t = useT(storeUpdatesCardMessages);
  const common = useT(commonMessages);
  const saveBar = useT(saveBarMessages);
  const queryClient = useQueryClient();
  const [enabled, setEnabled] = useState(saved.enabled ?? false);
  const [schedule, setSchedule] = useState(() => parseSchedule(saved.cron ?? DEFAULT_CRON));
  const [mode, setMode] = useState(saved.mode ?? "notify");
  const [includeCode, setIncludeCode] = useState(saved.include_code ?? false);
  const cron = formatSchedule(schedule);
  const value: StoreUpdatesSettings = { enabled, cron, mode, include_code: includeCode };
  const before: StoreUpdatesSettings = {
    enabled: saved.enabled ?? false,
    cron: saved.cron ?? DEFAULT_CRON,
    mode: saved.mode ?? "notify",
    include_code: saved.include_code ?? false,
  };
  const dirty = JSON.stringify(value) !== JSON.stringify(before);
  useUnsaved(dirty);
  const refetch = () => {
    void queryClient.invalidateQueries({ queryKey: ["settings-sections"] });
    void queryClient.invalidateQueries({ queryKey: ["store"] });
  };
  const save = useMutation({
    mutationFn: () => api("PUT", "/api/settings/sections/store_updates", { value }),
    onSuccess: () => {
      toast.success(t("savedCommitted"));
      refetch();
    },
    onError: (e) => toast.error(e.message),
  });
  const check = useMutation({
    mutationFn: () => api<StoreUpdatesStatus>("POST", "/api/store/updates/check"),
    onSuccess: (s) => {
      queryClient.setQueryData(["store", "updates"], s);
      refetch();
      toast.success(s.last ? summary(s.last) : t("checked"));
    },
    onError: (e) => toast.error(e.message),
  });
  const available = status.last ? Object.keys(status.last.available).length : 0;
  const failed = status.last ? Object.keys(status.last.failed).length + Object.keys(status.last.source_errors).length : 0;
  return (
    <CollapsibleCard
      storageKey="store-updates"
      title={t("title")}
      summary={
        <>
          {status.enabled && status.next_run_at ? <Badge variant="secondary">{t("next", { when: when(status.next_run_at) })}</Badge> : <Badge variant="outline">{t("notScheduled")}</Badge>}
          {available ? <Badge variant="warning">{t("nAvailable", { count: available })}</Badge> : null}
          {failed ? <Badge variant="destructive">{t("nFailed", { count: failed })}</Badge> : null}
          {dirty ? <Badge variant="warning">{saveBar("unsaved")}</Badge> : null}
        </>
      }
      actions={
        <Button size="sm" variant="outline" onClick={() => check.mutate()} disabled={check.isPending}>
          {check.isPending ? <Loader2 className="animate-spin" /> : <RefreshCw />} {t("checkNow")}
        </Button>
      }
    >
      <p className="text-sm text-muted-foreground">{t("description")}</p>

      <label className="flex items-center gap-2 text-sm">
        <Switch checked={enabled} onCheckedChange={setEnabled} aria-label={t("onSchedule")} /> {t("onSchedule")}
      </label>

      <ScheduleFields schedule={schedule} onChange={setSchedule} />

      <Label>
        {t("whenNewer")}
        <NativeSelect className="max-w-sm" value={mode} onChange={(e) => setMode(e.target.value as "notify" | "update")}>
          <option value="notify">{t("notify")}</option>
          <option value="update">{t("install")}</option>
        </NativeSelect>
        <Hint>{t("modeHint")}</Hint>
      </Label>
      {mode === "update" ? (
        <CheckRow
          label={t("includeCode")}
          hint={t("includeCodeHint")}
          checked={includeCode}
          onChange={setIncludeCode}
        />
      ) : null}

      <div className="flex justify-end">
        <Button size="sm" onClick={() => save.mutate()} disabled={!dirty || cron.length === 0 || save.isPending}>
          <Save /> {common("save")}
        </Button>
      </div>

      <div className="space-y-1 border-t pt-3 text-sm">
        {status.last ? <Badge variant="outline">{t("lastChecked", { when: when(status.last.checked_at) })}</Badge> : null}
        {status.last ? <LastRun outcome={status.last} /> : null}
      </div>
    </CollapsibleCard>
  );
}

/** How often a check runs: every day, week or few hours, or cron expressions. */
export function ScheduleFields({ schedule, onChange }: { schedule: Schedule; onChange: (s: Schedule) => void }) {
  const t = useT(storeUpdatesCardMessages);
  const set = (patch: Partial<Schedule>) => onChange({ ...schedule, ...patch });
  return (
    <>
      <div className="grid gap-3 sm:grid-cols-2">
        <Label>
          {t("howOften")}
          <NativeSelect value={schedule.repeat} onChange={(e) => set({ repeat: e.target.value as Repeat })}>
            <option value="daily">{t("everyDay")}</option>
            <option value="weekly">{t("everyWeek")}</option>
            <option value="hours">{t("everyFewHours")}</option>
            <option value="custom">{t("cronExpression")}</option>
          </NativeSelect>
        </Label>
        {schedule.repeat === "weekly" ? (
          <Label>
            {t("on")}
            <NativeSelect value={schedule.day} onChange={(e) => set({ day: Number(e.target.value) })}>
              {dayNames().map((d, i) => (
                <option key={i} value={i}>
                  {d}
                </option>
              ))}
            </NativeSelect>
          </Label>
        ) : null}
        {schedule.repeat === "daily" || schedule.repeat === "weekly" ? (
          <Label>
            {t("at")}
            <Input type="time" className="w-36" value={schedule.time} onChange={(e) => e.target.value && set({ time: e.target.value })} />
          </Label>
        ) : null}
        {schedule.repeat === "hours" ? (
          <Label>
            {t("every")}
            <NativeSelect value={schedule.hours} onChange={(e) => set({ hours: Number(e.target.value) })}>
              {[1, 2, 3, 4, 6, 8, 12].map((n) => (
                <option key={n} value={n}>
                  {t("nHours", { count: n })}
                </option>
              ))}
            </NativeSelect>
          </Label>
        ) : null}
        {schedule.repeat === "custom" ? (
          <Label className="sm:col-span-2">
            {t("cron")}
            <textarea
              spellCheck={false}
              rows={2}
              className="w-full rounded-md border bg-transparent px-3 py-2 font-mono text-sm"
              placeholder="0 6 * * *"
              value={schedule.custom}
              onChange={(e) => set({ custom: e.target.value })}
            />
            <Hint>{t("cronHint")}</Hint>
          </Label>
        ) : null}
      </div>
      <Hint>{t("timezoneHint")}</Hint>
    </>
  );
}

function summary(o: StoreUpdateOutcome): string {
  const t = tr(storeUpdatesCardMessages);
  const parts = (
    [
      [Object.keys(o.updated).length, "nUpdated"],
      [Object.keys(o.available).length, "nAvailable"],
      [Object.keys(o.skipped).length, "nLeft"],
      [Object.keys(o.failed).length, "nFailed"],
    ] as [number, "nUpdated" | "nAvailable" | "nLeft" | "nFailed"][]
  ).filter(([n]) => n);
  return parts.length ? parts.map(([n, w]) => t(w, { count: n })).join(", ") : t("allUpToDate");
}

function LastRun({ outcome }: { outcome: StoreUpdateOutcome }) {
  const t = useT(storeUpdatesCardMessages);
  const rows: [string, Record<string, string>, string][] = [
    [t("rowUpdated"), outcome.updated, "text-foreground"],
    [t("rowAvailable"), outcome.available, "text-foreground"],
    [t("rowLeft"), outcome.skipped, "text-muted-foreground"],
    [t("rowFailed"), outcome.failed, "text-destructive"],
    [t("rowSources"), outcome.source_errors, "text-destructive"],
  ];
  const shown = rows.filter(([, items]) => Object.keys(items).length);
  if (!shown.length) return <p className="text-muted-foreground">{t("allUpToDate")}</p>;
  return (
    <div className="space-y-1">
      {shown.map(([title, items, tone]) => (
        <div key={title}>
          <span className="font-medium">{title}:</span>{" "}
          <span className={tone}>
            {Object.entries(items)
              .map(([k, v]) => `${k.replace(":", " ")} (${v})`)
              .join(", ")}
          </span>
        </div>
      ))}
    </div>
  );
}
