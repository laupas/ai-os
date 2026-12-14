import type { Translation } from "@/i18n/i18n";
import type { cronScheduleMessages } from "@/i18n/messages/cron-schedule";

export default {
  everyDay: "codziennie",
  weekdays: "w dni robocze",
  weekends: "w weekendy",
  onDay: "co tydzień: {day}",
  onDays: "w dni: {days}",
  range: " między {from}:00 a {to}:59",
  daily: "{days} o {time}",
  hourly: "Co godzinę o :{minute}{range}, {days}",
  minutes: {
    one: "Co minutę{range}, {days}",
    few: "Co {count} minuty{range}, {days}",
    many: "Co {count} minut{range}, {days}",
    other: "Co {count} minuty{range}, {days}",
  },
  monthly: "Co miesiąc, {count}. dnia, o {time}",
} satisfies Translation<typeof cronScheduleMessages>;
