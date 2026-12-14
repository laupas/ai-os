import type { Translation } from "@/i18n/i18n";
import type { cronScheduleMessages } from "@/i18n/messages/cron-schedule";

export default {
  everyDay: "ogni giorno",
  weekdays: "nei giorni feriali",
  weekends: "nel fine settimana",
  onDay: "ogni {day}",
  onDays: "nei giorni {days}",
  range: " tra le {from}:00 e le {to}:59",
  daily: "{days} alle {time}",
  hourly: "Ogni ora a :{minute}{range}, {days}",
  minutes: {
    one: "Ogni minuto{range}, {days}",
    other: "Ogni {count} minuti{range}, {days}",
  },
  monthly: "Ogni mese il giorno {count} alle {time}",
} satisfies Translation<typeof cronScheduleMessages>;
