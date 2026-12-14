/**
 * A cron line as a form a person can fill in, and back. Only the shapes the form
 * offers are parsed; anything else stays a custom line, shown as written.
 */

import { locale, tr } from "@/i18n/i18n";
import { cronScheduleMessages } from "@/i18n/messages/cron-schedule";

export type Frequency = "daily" | "hourly" | "minutes" | "monthly" | "custom";

export interface Schedule {
  frequency: Frequency;
  /** Weekdays it runs on, 0 = Sunday … 6 = Saturday. */
  days: number[];
  /** "HH:MM", for daily and monthly. */
  time: string;
  /** Minute past the hour, for hourly. */
  minute: number;
  /** Every how many minutes, for minutes. */
  every: number;
  /** Hours it is limited to (inclusive), for hourly and minutes. */
  fromHour: number;
  toHour: number;
  /** Day of the month, for monthly. */
  dayOfMonth: number;
  /** The raw line, for custom. */
  cron: string;
}

export const ALL_DAYS = [1, 2, 3, 4, 5, 6, 0];
export const WEEKDAYS = [1, 2, 3, 4, 5];

/** A weekday's name in the console's language, 0 = Sunday (7 January 2024 was one). */
function dayName(day: number, weekday: "short" | "long"): string {
  return new Intl.DateTimeFormat(locale(), { weekday, timeZone: "UTC" }).format(new Date(Date.UTC(2024, 0, 7 + day)));
}

/** "Mon", "Tue" … in the console's language, read when shown: `DAY_SHORT[d]`. */
export const DAY_SHORT: Readonly<Record<number, string>> = Object.defineProperties(
  {},
  Object.fromEntries([0, 1, 2, 3, 4, 5, 6].map((d) => [d, { get: () => dayName(d, "short"), enumerable: true }])),
);
export const MINUTE_STEPS = [5, 10, 15, 20, 30];

export const defaultSchedule = (): Schedule => ({
  frequency: "daily",
  days: [...WEEKDAYS],
  time: "07:00",
  minute: 0,
  every: 15,
  fromHour: 0,
  toHour: 23,
  dayOfMonth: 1,
  cron: "0 7 * * 1-5",
});

const pad = (n: number) => String(n).padStart(2, "0");
const int = (s: string) => (/^\d+$/.test(s) ? Number(s) : NaN);

/** "1-5", "1,3,5", "*" → weekday numbers; null when it is not a plain day list. */
function parseDays(field: string): number[] | null {
  if (field === "*") return [...ALL_DAYS];
  const days = new Set<number>();
  for (const part of field.split(",")) {
    const [a, b] = part.split("-");
    const from = int(a);
    const to = b === undefined ? from : int(b);
    if (Number.isNaN(from) || Number.isNaN(to) || from > to || to > 7) return null;
    for (let d = from; d <= to; d++) days.add(d % 7);
  }
  return [...days];
}

function formatDays(days: number[]): string {
  const sorted = [...new Set(days)].sort((a, b) => a - b);
  if (sorted.length === 7 || sorted.length === 0) return "*";
  // Ranges within 0..6, e.g. [1,2,3,4,5] → "1-5", [0,6] → "0,6".
  const parts: string[] = [];
  for (let i = 0; i < sorted.length; ) {
    let j = i;
    while (j + 1 < sorted.length && sorted[j + 1] === sorted[j] + 1) j++;
    parts.push(j - i >= 2 ? `${sorted[i]}-${sorted[j]}` : sorted.slice(i, j + 1).join(","));
    i = j + 1;
  }
  return parts.join(",");
}

/** "*", "8-18", "9" → [from, to]; null otherwise. */
function parseHours(field: string): [number, number] | null {
  if (field === "*") return [0, 23];
  const [a, b] = field.split("-");
  const from = int(a);
  const to = b === undefined ? from : int(b);
  if (Number.isNaN(from) || Number.isNaN(to) || from > to || to > 23) return null;
  return [from, to];
}

const hourField = (from: number, to: number) => (from === 0 && to === 23 ? "*" : from === to ? `${from}` : `${from}-${to}`);

export function parseCron(line: string): Schedule {
  const base = { ...defaultSchedule(), cron: line.trim() };
  const custom = { ...base, frequency: "custom" as const };
  const f = line.trim().split(/\s+/);
  if (f.length !== 5) return custom;
  const [min, hour, dom, month, dow] = f;
  if (month !== "*") return custom;
  const days = parseDays(dow);
  // Monthly: "M H D * *"
  if (dom !== "*") {
    const d = int(dom);
    const m = int(min);
    const h = int(hour);
    if (dow !== "*" || [d, m, h].some(Number.isNaN) || d < 1 || d > 31 || m > 59 || h > 23) return custom;
    return { ...base, frequency: "monthly", dayOfMonth: d, time: `${pad(h)}:${pad(m)}` };
  }
  if (!days) return custom;
  // Every N minutes: "*/N H * * D"
  const step = /^\*\/(\d+)$/.exec(min);
  if (step || min === "*") {
    const hours = parseHours(hour);
    const every = step ? Number(step[1]) : 1;
    if (!hours || !MINUTE_STEPS.includes(every)) return custom;
    return { ...base, frequency: "minutes", every, days, fromHour: hours[0], toHour: hours[1] };
  }
  const m = int(min);
  if (Number.isNaN(m) || m > 59) return custom;
  // Daily at a time: "M H * * D"
  const h = int(hour);
  if (!Number.isNaN(h)) {
    if (h > 23) return custom;
    return { ...base, frequency: "daily", days, time: `${pad(h)}:${pad(m)}` };
  }
  // Hourly: "M * * * D" or "M 8-18 * * D"
  const hours = parseHours(hour);
  if (!hours) return custom;
  return { ...base, frequency: "hourly", minute: m, days, fromHour: hours[0], toHour: hours[1] };
}

export function buildCron(s: Schedule): string {
  const [h, m] = (s.time || "00:00").split(":").map(Number);
  const dow = formatDays(s.days);
  switch (s.frequency) {
    case "daily":
      return `${m} ${h} * * ${dow}`;
    case "hourly":
      return `${s.minute} ${hourField(s.fromHour, s.toHour)} * * ${dow}`;
    case "minutes":
      return `*/${s.every} ${hourField(s.fromHour, s.toHour)} * * ${dow}`;
    case "monthly":
      return `${m} ${h} ${s.dayOfMonth} * *`;
    case "custom":
      return s.cron.trim();
  }
}

function describeDays(days: number[]): string {
  const t = tr(cronScheduleMessages);
  const set = new Set(days);
  if (set.size === 7 || set.size === 0) return t("everyDay");
  if (set.size === 5 && WEEKDAYS.every((d) => set.has(d))) return t("weekdays");
  if (set.size === 2 && set.has(0) && set.has(6)) return t("weekends");
  if (set.size === 1) return t("onDay", { day: dayName([...set][0], "long") });
  return t("onDays", { days: ALL_DAYS.filter((d) => set.has(d)).map((d) => DAY_SHORT[d]).join(", ") });
}

const ordinal = (n: number) => {
  const s = n % 100 >= 11 && n % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] ?? "th";
  return `${n}${s}`;
};

const hourRange = (from: number, to: number) =>
  from === 0 && to === 23 ? "" : tr(cronScheduleMessages)("range", { from: pad(from), to: pad(to) });

const capitalise = (text: string) => `${text.charAt(0).toLocaleUpperCase(locale())}${text.slice(1)}`;

/** A cron line in words; the line itself when it is not a shape the form makes. */
export function describeCron(line: string): string {
  const t = tr(cronScheduleMessages);
  const s = parseCron(line);
  switch (s.frequency) {
    case "daily":
      return capitalise(t("daily", { days: describeDays(s.days), time: s.time }));
    case "hourly":
      return t("hourly", { minute: pad(s.minute), range: hourRange(s.fromHour, s.toHour), days: describeDays(s.days) });
    case "minutes":
      return t("minutes", { count: s.every, range: hourRange(s.fromHour, s.toHour), days: describeDays(s.days) });
    case "monthly":
      // English says "the 1st"; the other languages take the plain number.
      return t("monthly", { count: s.dayOfMonth, ordinal: ordinal(s.dayOfMonth), time: s.time });
    case "custom":
      return line;
  }
}
