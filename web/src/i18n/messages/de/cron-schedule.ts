import type { Translation } from "@/i18n/i18n";
import type { cronScheduleMessages } from "@/i18n/messages/cron-schedule";

export default {
  everyDay: "jeden Tag",
  weekdays: "werktags",
  weekends: "am Wochenende",
  onDay: "jeden {day}",
  onDays: "am {days}",
  range: " zwischen {from}:00 und {to}:59",
  daily: "{days} um {time}",
  hourly: "Stündlich um :{minute}{range}, {days}",
  minutes: {
    one: "Jede Minute{range}, {days}",
    other: "Alle {count} Minuten{range}, {days}",
  },
  monthly: "Monatlich am {count}. um {time}",
} satisfies Translation<typeof cronScheduleMessages>;
