import type { Translation } from "@/i18n/i18n";
import type { cronScheduleMessages } from "@/i18n/messages/cron-schedule";

export default {
  everyDay: "tous les jours",
  weekdays: "en semaine",
  weekends: "le week-end",
  onDay: "le {day}",
  onDays: "les {days}",
  range: " entre {from}:00 et {to}:59",
  daily: "{days} à {time}",
  hourly: "Toutes les heures à :{minute}{range}, {days}",
  minutes: {
    one: "Chaque minute{range}, {days}",
    other: "Toutes les {count} minutes{range}, {days}",
  },
  monthly: {
    one: "Tous les mois le 1er à {time}",
    other: "Tous les mois le {count} à {time}",
  },
} satisfies Translation<typeof cronScheduleMessages>;
