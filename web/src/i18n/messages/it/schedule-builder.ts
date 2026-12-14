import type { Translation } from "@/i18n/i18n";
import type { scheduleBuilderMessages } from "@/i18n/messages/schedule-builder";

export default {
  daily: "A un'ora del giorno",
  hourly: "Ogni ora",
  minutes: "Ogni pochi minuti",
  monthly: "Una volta al mese",
  custom: "Personalizzata (cron)",
  addTime: "Aggiungi un altro orario",
  runs: "Esecuzione",
  removeTime: "Rimuovi questo orario",
  onDay: "Il giorno",
  skipped: "I mesi senza questo giorno vengono saltati.",
  at: "Alle",
  atMinute: "Al minuto",
  every: "Ogni",
  nMinutes: {
    one: "{count} minuto",
    other: "{count} minuti",
  },
  from: "Da",
  until: "Fino a",
  cronExpression: "Espressione cron",
  cronHint: "minuto ora giorno-del-mese mese giorno-della-settimana · {example} è nei giorni feriali alle 07:00",
  everyDay: "Ogni giorno",
  weekdays: "Giorni feriali",
  weekends: "Fine settimana",
  on: "Nei giorni",
  nextRuns: "Prossime esecuzioni ({timezone})",
} satisfies Translation<typeof scheduleBuilderMessages>;
