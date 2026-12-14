import type { Translation } from "@/i18n/i18n";
import type { scheduleBuilderMessages } from "@/i18n/messages/schedule-builder";

export default {
  daily: "À une heure de la journée",
  hourly: "Toutes les heures",
  minutes: "Toutes les quelques minutes",
  monthly: "Une fois par mois",
  custom: "Personnalisé (cron)",
  addTime: "Ajouter une autre heure",
  runs: "S'exécute",
  removeTime: "Supprimer cette heure",
  onDay: "Le jour",
  skipped: "Les mois sans ce jour sont ignorés.",
  at: "À",
  atMinute: "À la minute",
  every: "Toutes les",
  nMinutes: {
    one: "{count} minute",
    other: "{count} minutes",
  },
  from: "De",
  until: "Jusqu'à",
  cronExpression: "Expression cron",
  cronHint: "minute heure jour-du-mois mois jour-de-semaine · {example} signifie en semaine à 07:00",
  everyDay: "Tous les jours",
  weekdays: "En semaine",
  weekends: "Week-ends",
  on: "Les",
  nextRuns: "Prochaines exécutions ({timezone})",
} satisfies Translation<typeof scheduleBuilderMessages>;
