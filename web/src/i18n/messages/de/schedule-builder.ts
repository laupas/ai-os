import type { Translation } from "@/i18n/i18n";
import type { scheduleBuilderMessages } from "@/i18n/messages/schedule-builder";

export default {
  daily: "Zu einer Tageszeit",
  hourly: "Jede Stunde",
  minutes: "Alle paar Minuten",
  monthly: "Einmal im Monat",
  custom: "Eigene (Cron)",
  addTime: "Weitere Zeit hinzufügen",
  runs: "Läuft",
  removeTime: "Diese Zeit entfernen",
  onDay: "Am Tag",
  skipped: "Monate ohne diesen Tag werden übersprungen.",
  at: "Um",
  atMinute: "Bei Minute",
  every: "Alle",
  nMinutes: {
    one: "{count} Minute",
    other: "{count} Minuten",
  },
  from: "Von",
  until: "Bis",
  cronExpression: "Cron-Ausdruck",
  cronHint: "Minute Stunde Monatstag Monat Wochentag · {example} heisst werktags um 07:00",
  everyDay: "Jeden Tag",
  weekdays: "Werktags",
  weekends: "Wochenenden",
  on: "An",
  nextRuns: "Nächste Läufe ({timezone})",
} satisfies Translation<typeof scheduleBuilderMessages>;
