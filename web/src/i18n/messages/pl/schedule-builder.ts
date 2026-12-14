import type { Translation } from "@/i18n/i18n";
import type { scheduleBuilderMessages } from "@/i18n/messages/schedule-builder";

export default {
  daily: "O określonej porze dnia",
  hourly: "Co godzinę",
  minutes: "Co kilka minut",
  monthly: "Raz w miesiącu",
  custom: "Własny (cron)",
  addTime: "Dodaj kolejny termin",
  runs: "Uruchamiane",
  removeTime: "Usuń ten termin",
  onDay: "W dniu",
  skipped: "Miesiące bez tego dnia są pomijane.",
  at: "O",
  atMinute: "W minucie",
  every: "Co",
  nMinutes: {
    one: "{count} minutę",
    few: "{count} minuty",
    many: "{count} minut",
    other: "{count} minuty",
  },
  from: "Od",
  until: "Do",
  cronExpression: "Wyrażenie cron",
  cronHint: "minuta godzina dzień-miesiąca miesiąc dzień-tygodnia · {example} to dni robocze o 07:00",
  everyDay: "Codziennie",
  weekdays: "Dni robocze",
  weekends: "Weekendy",
  on: "W dni",
  nextRuns: "Następne uruchomienia ({timezone})",
} satisfies Translation<typeof scheduleBuilderMessages>;
