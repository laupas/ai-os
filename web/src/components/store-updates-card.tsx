import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, RefreshCw, Save } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CheckRow } from "@/components/ui/checkbox";
import { Hint, Input, Label, NativeSelect } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { api, type SettingsSections, type StoreUpdateOutcome, type StoreUpdatesSettings, type StoreUpdatesStatus } from "@/lib/api";
import { useUnsaved } from "@/lib/router";
import { when } from "@/lib/utils";

// The scheduled Store check: `store_updates` in aios.yaml, saved like any other
// section (a commit, applied at once), plus its state from /api/store/updates.

const DEFAULT_CRON = ["0 6 * * *"];
const DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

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
      toast.success("Saved and committed. Applies at once.");
      refetch();
    },
    onError: (e) => toast.error(e.message),
  });
  const check = useMutation({
    mutationFn: () => api<StoreUpdatesStatus>("POST", "/api/store/updates/check"),
    onSuccess: (s) => {
      queryClient.setQueryData(["store", "updates"], s);
      refetch();
      toast.success(s.last ? summary(s.last) : "Checked.");
    },
    onError: (e) => toast.error(e.message),
  });
  return (
    <Card className="space-y-4 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex-1">
          <div className="font-medium">Scheduled updates</div>
          <p className="text-sm text-muted-foreground">
            Fetches the sources on a schedule and tells the owners (Slack, Teams) about newer versions of what was installed from them, or installs them.
          </p>
        </div>
        <Button size="sm" variant="outline" onClick={() => check.mutate()} disabled={check.isPending}>
          {check.isPending ? <Loader2 className="animate-spin" /> : <RefreshCw />} Check now
        </Button>
        <Button size="sm" onClick={() => save.mutate()} disabled={!dirty || cron.length === 0 || save.isPending}>
          <Save /> Save
        </Button>
      </div>

      <label className="flex items-center gap-2 text-sm">
        <Switch checked={enabled} onCheckedChange={setEnabled} aria-label="Check on a schedule" /> Check on a schedule
      </label>

      <ScheduleFields schedule={schedule} onChange={setSchedule} />

      <Label>
        When there is a newer version
        <NativeSelect className="max-w-sm" value={mode} onChange={(e) => setMode(e.target.value as "notify" | "update")}>
          <option value="notify">Tell the owners</option>
          <option value="update">Install it, then tell the owners</option>
        </NativeSelect>
        <Hint>An update keeps who has an item, whether it is on and its own settings, as Update does. One whose new version asks for a variable with no value yet is left for you.</Hint>
      </Label>
      {mode === "update" ? (
        <CheckRow
          label="Also install code connectors"
          hint="They are programs that run on this server; without this they are only reported."
          checked={includeCode}
          onChange={setIncludeCode}
        />
      ) : null}

      <div className="space-y-1 border-t pt-3 text-sm">
        <div className="flex flex-wrap gap-2">
          {status.enabled && status.next_run_at ? <Badge variant="secondary">next {when(status.next_run_at)}</Badge> : <Badge variant="outline">not scheduled</Badge>}
          {status.last ? <Badge variant="outline">last checked {when(status.last.checked_at)}</Badge> : null}
        </div>
        {status.last ? <LastRun outcome={status.last} /> : null}
      </div>
    </Card>
  );
}

/** How often a check runs: every day, week or few hours, or cron expressions. */
export function ScheduleFields({ schedule, onChange }: { schedule: Schedule; onChange: (s: Schedule) => void }) {
  const set = (patch: Partial<Schedule>) => onChange({ ...schedule, ...patch });
  return (
    <>
      <div className="grid gap-3 sm:grid-cols-2">
        <Label>
          How often
          <NativeSelect value={schedule.repeat} onChange={(e) => set({ repeat: e.target.value as Repeat })}>
            <option value="daily">Every day</option>
            <option value="weekly">Every week</option>
            <option value="hours">Every few hours</option>
            <option value="custom">Cron expression</option>
          </NativeSelect>
        </Label>
        {schedule.repeat === "weekly" ? (
          <Label>
            On
            <NativeSelect value={schedule.day} onChange={(e) => set({ day: Number(e.target.value) })}>
              {DAYS.map((d, i) => (
                <option key={d} value={i}>
                  {d}
                </option>
              ))}
            </NativeSelect>
          </Label>
        ) : null}
        {schedule.repeat === "daily" || schedule.repeat === "weekly" ? (
          <Label>
            At
            <Input type="time" className="w-36" value={schedule.time} onChange={(e) => e.target.value && set({ time: e.target.value })} />
          </Label>
        ) : null}
        {schedule.repeat === "hours" ? (
          <Label>
            Every
            <NativeSelect value={schedule.hours} onChange={(e) => set({ hours: Number(e.target.value) })}>
              {[1, 2, 3, 4, 6, 8, 12].map((n) => (
                <option key={n} value={n}>
                  {n} hour{n > 1 ? "s" : ""}
                </option>
              ))}
            </NativeSelect>
          </Label>
        ) : null}
        {schedule.repeat === "custom" ? (
          <Label className="sm:col-span-2">
            Cron
            <textarea
              spellCheck={false}
              rows={2}
              className="w-full rounded-md border bg-transparent px-3 py-2 font-mono text-sm"
              placeholder="0 6 * * *"
              value={schedule.custom}
              onChange={(e) => set({ custom: e.target.value })}
            />
            <Hint>Five fields, one expression per line; the earliest next one runs.</Hint>
          </Label>
        ) : null}
      </div>
      <Hint>Times are in the time zone under Settings → General.</Hint>
    </>
  );
}

function summary(o: StoreUpdateOutcome): string {
  const parts = [
    [Object.keys(o.updated).length, "updated"],
    [Object.keys(o.available).length, "available"],
    [Object.keys(o.skipped).length, "left for you"],
    [Object.keys(o.failed).length, "failed"],
  ].filter(([n]) => n) as [number, string][];
  return parts.length ? parts.map(([n, w]) => `${n} ${w}`).join(", ") : "Everything is up to date.";
}

function LastRun({ outcome }: { outcome: StoreUpdateOutcome }) {
  const rows: [string, Record<string, string>, string][] = [
    ["Updated", outcome.updated, "text-foreground"],
    ["Available", outcome.available, "text-foreground"],
    ["Left for you", outcome.skipped, "text-muted-foreground"],
    ["Failed", outcome.failed, "text-destructive"],
    ["Sources not fetched", outcome.source_errors, "text-destructive"],
  ];
  const shown = rows.filter(([, items]) => Object.keys(items).length);
  if (!shown.length) return <p className="text-muted-foreground">Everything is up to date.</p>;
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
