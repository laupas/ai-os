import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { CalendarClock, Plus, Trash2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Button } from "@/components/ui/button";
import { Hint, Input, Label, NativeSelect } from "@/components/ui/input";
import { locale, useT } from "@/i18n/i18n";
import { scheduleBuilderMessages } from "@/i18n/messages/schedule-builder";
import { api } from "@/lib/api";
import {
  ALL_DAYS,
  buildCron,
  DAY_SHORT,
  defaultSchedule,
  describeCron,
  type Frequency,
  MINUTE_STEPS,
  parseCron,
  type Schedule,
  WEEKDAYS,
} from "@/lib/cron-schedule";
import { cn } from "@/lib/utils";

// The second of each pair is the message key of its label.
const FREQUENCIES: [Frequency, "daily" | "hourly" | "minutes" | "monthly" | "custom"][] = [
  ["daily", "daily"],
  ["hourly", "hourly"],
  ["minutes", "minutes"],
  ["monthly", "monthly"],
  ["custom", "custom"],
];

const HOURS = Array.from({ length: 24 }, (_, h) => h);
const pad = (n: number) => String(n).padStart(2, "0");

/**
 * Edits a trigger's cron lines as forms: how often, on which days, at what time.
 * A line the form cannot express stays a custom cron line. Shows the next runs,
 * worked out by the server in the trigger's time zone.
 */
export function ScheduleBuilder({
  cron,
  timezone,
  onChange,
}: {
  cron: string[];
  timezone: string;
  onChange: (cron: string[]) => void;
}) {
  // The forms are the state; the cron lines follow from them. Parsed once, so a
  // half-typed custom line does not jump to another frequency.
  const t = useT(scheduleBuilderMessages);
  const [rows, setRows] = useState<Schedule[]>(() => (cron.length ? cron.map(parseCron) : [defaultSchedule()]));
  const update = (next: Schedule[]) => {
    setRows(next);
    onChange(next.map(buildCron).filter(Boolean));
  };
  const lines = useMemo(() => rows.map(buildCron).filter(Boolean), [rows]);
  return (
    <div className="space-y-3">
      {rows.map((row, i) => (
        <ScheduleRow
          key={i}
          row={row}
          onChange={(r) => update(rows.map((x, j) => (j === i ? r : x)))}
          onRemove={rows.length > 1 ? () => update(rows.filter((_, j) => j !== i)) : undefined}
        />
      ))}
      <Button type="button" size="sm" variant="outline" onClick={() => update([...rows, defaultSchedule()])}>
        <Plus /> {t("addTime")}
      </Button>
      <NextRuns cron={lines} timezone={timezone} />
    </div>
  );
}

function ScheduleRow({
  row,
  onChange,
  onRemove,
}: {
  row: Schedule;
  onChange: (row: Schedule) => void;
  onRemove?: () => void;
}) {
  const t = useT(scheduleBuilderMessages);
  const set = (patch: Partial<Schedule>) => onChange({ ...row, ...patch });
  const setFrequency = (frequency: Frequency) =>
    // Switching to custom starts from what the form said, so nothing is lost.
    set(frequency === "custom" ? { frequency, cron: buildCron(row) } : { frequency });
  const line = buildCron(row);
  return (
    <div className="space-y-3 rounded-lg border p-3">
      <div className="flex items-end gap-2">
        <Label className="flex-1">
          {t("runs")}
          <NativeSelect value={row.frequency} onChange={(e) => setFrequency(e.target.value as Frequency)}>
            {FREQUENCIES.map(([value, label]) => (
              <option key={value} value={value}>
                {t(label)}
              </option>
            ))}
          </NativeSelect>
        </Label>
        {onRemove ? (
          <Button type="button" size="icon" variant="ghost" onClick={onRemove} aria-label={t("removeTime")}>
            <Trash2 />
          </Button>
        ) : null}
      </div>

      {row.frequency === "daily" || row.frequency === "monthly" ? (
        <div className="grid gap-3 sm:grid-cols-2">
          {row.frequency === "monthly" ? (
            <Label>
              {t("onDay")}
              <NativeSelect value={row.dayOfMonth} onChange={(e) => set({ dayOfMonth: Number(e.target.value) })}>
                {Array.from({ length: 31 }, (_, d) => d + 1).map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </NativeSelect>
              {row.dayOfMonth > 28 ? <Hint>{t("skipped")}</Hint> : null}
            </Label>
          ) : null}
          <Label>
            {t("at")}
            <Input type="time" required value={row.time} onChange={(e) => set({ time: e.target.value })} />
          </Label>
        </div>
      ) : null}

      {row.frequency === "hourly" ? (
        <Label>
          {t("atMinute")}
          <NativeSelect value={row.minute} onChange={(e) => set({ minute: Number(e.target.value) })}>
            {Array.from({ length: 12 }, (_, k) => k * 5).map((m) => (
              <option key={m} value={m}>
                :{pad(m)}
              </option>
            ))}
            {row.minute % 5 ? <option value={row.minute}>:{pad(row.minute)}</option> : null}
          </NativeSelect>
        </Label>
      ) : null}

      {row.frequency === "minutes" ? (
        <Label>
          {t("every")}
          <NativeSelect value={row.every} onChange={(e) => set({ every: Number(e.target.value) })}>
            {MINUTE_STEPS.map((m) => (
              <option key={m} value={m}>
                {t("nMinutes", { count: m })}
              </option>
            ))}
          </NativeSelect>
        </Label>
      ) : null}

      {row.frequency === "hourly" || row.frequency === "minutes" ? (
        <div className="grid grid-cols-2 gap-3">
          <Label>
            {t("from")}
            <NativeSelect
              value={row.fromHour}
              onChange={(e) => {
                const fromHour = Number(e.target.value);
                set({ fromHour, toHour: Math.max(fromHour, row.toHour) });
              }}
            >
              {HOURS.map((h) => (
                <option key={h} value={h}>
                  {pad(h)}:00
                </option>
              ))}
            </NativeSelect>
          </Label>
          <Label>
            {t("until")}
            <NativeSelect value={row.toHour} onChange={(e) => set({ toHour: Number(e.target.value) })}>
              {HOURS.filter((h) => h >= row.fromHour).map((h) => (
                <option key={h} value={h}>
                  {pad(h)}:59
                </option>
              ))}
            </NativeSelect>
          </Label>
        </div>
      ) : null}

      {row.frequency !== "monthly" && row.frequency !== "custom" ? (
        <DayPicker days={row.days} onChange={(days) => set({ days })} />
      ) : null}

      {row.frequency === "custom" ? (
        <Label>
          {t("cronExpression")}
          <Input
            className="font-mono"
            required
            value={row.cron}
            onChange={(e) => set({ cron: e.target.value })}
            placeholder="0 7 * * 1-5"
          />
          <Hint>
            {t.rich("cronHint", { example: <code>0 7 * * 1-5</code> })}
          </Hint>
        </Label>
      ) : null}

      {line ? (
        <div className="flex flex-wrap items-center gap-x-2 text-xs text-muted-foreground">
          <span>{describeCron(line)}</span>
          {row.frequency !== "custom" ? <code className="rounded bg-muted px-1.5 py-0.5">{line}</code> : null}
        </div>
      ) : null}
    </div>
  );
}

function DayPicker({ days, onChange }: { days: number[]; onChange: (days: number[]) => void }) {
  const set = new Set(days);
  const t = useT(scheduleBuilderMessages);
  const same = (list: number[]) => list.length === set.size && list.every((d) => set.has(d));
  const presets: [string, number[]][] = [
    [t("everyDay"), ALL_DAYS],
    [t("weekdays"), WEEKDAYS],
    [t("weekends"), [6, 0]],
  ];
  return (
    <div className="space-y-1.5">
      <div className="text-sm font-medium">{t("on")}</div>
      <div className="flex flex-wrap gap-1">
        {ALL_DAYS.map((d) => (
          <button
            key={d}
            type="button"
            aria-pressed={set.has(d)}
            onClick={() => {
              const next = set.has(d) ? days.filter((x) => x !== d) : [...days, d];
              if (next.length) onChange(next);
            }}
            className={cn(
              "h-8 min-w-11 rounded-md border px-2 text-xs font-medium transition-colors pointer-coarse:h-10",
              set.has(d) ? "border-primary bg-primary text-primary-foreground" : "hover:bg-muted",
            )}
          >
            {DAY_SHORT[d]}
          </button>
        ))}
      </div>
      <div className="flex flex-wrap gap-1">
        {presets.map(([label, list]) => (
          <Button
            key={label}
            type="button"
            size="sm"
            variant={same(list) ? "secondary" : "ghost"}
            className="h-7 px-2 text-xs"
            onClick={() => onChange([...list])}
          >
            {label}
          </Button>
        ))}
      </div>
    </div>
  );
}

function NextRuns({ cron, timezone }: { cron: string[]; timezone: string }) {
  const t = useT(scheduleBuilderMessages);
  // Waits until typing pauses, so a custom line is not sent on every key.
  const [key, setKey] = useState({ cron, timezone });
  useEffect(() => {
    const timer = setTimeout(() => setKey({ cron, timezone }), 400);
    return () => clearTimeout(timer);
  }, [cron.join("\n"), timezone]); // eslint-disable-line react-hooks/exhaustive-deps
  const { data, error } = useQuery({
    queryKey: ["trigger-preview", key.cron, key.timezone],
    queryFn: () => api<{ next: string[] }>("POST", "/api/triggers/preview", key),
    enabled: key.cron.length > 0 && key.timezone.trim() !== "",
    placeholderData: keepPreviousData,
    retry: false,
  });
  if (!cron.length) return null;
  if (error) return <p className="text-xs text-destructive">{error.message}</p>;
  if (!data?.next.length) return null;
  const format = (iso: string) => {
    try {
      return new Intl.DateTimeFormat(locale(), {
        timeZone: key.timezone,
        weekday: "short",
        day: "numeric",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
      }).format(new Date(iso));
    } catch {
      return new Date(iso).toLocaleString(locale());
    }
  };
  return (
    <div className="rounded-lg bg-muted/50 p-3 text-xs">
      <div className="mb-1 flex items-center gap-1.5 font-medium">
        <CalendarClock className="size-3.5" /> {t("nextRuns", { timezone: key.timezone })}
      </div>
      <ul className="space-y-0.5 text-muted-foreground">
        {data.next.map((run) => (
          <li key={run}>{format(run)}</li>
        ))}
      </ul>
    </div>
  );
}
