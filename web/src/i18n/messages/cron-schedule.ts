import { defineMessages } from "@/i18n/i18n";

/** A schedule in words. Day names come from `Intl` in the console's language. */
export const cronScheduleMessages = defineMessages("cron-schedule", {
  everyDay: "every day",
  weekdays: "on weekdays",
  weekends: "on weekends",
  onDay: "on {day}s",
  onDays: "on {days}",
  range: " between {from}:00 and {to}:59",
  daily: "{days} at {time}",
  hourly: "Every hour at :{minute}{range}, {days}",
  minutes: {
    one: "Every minute{range}, {days}",
    other: "Every {count} minutes{range}, {days}",
  },
  monthly: "Monthly on the {ordinal} at {time}",
});
