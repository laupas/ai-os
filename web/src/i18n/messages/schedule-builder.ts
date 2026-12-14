import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/schedule-builder.ts. */
export const scheduleBuilderMessages = defineMessages("schedule-builder", {
  daily: "At a time of day",
  hourly: "Every hour",
  minutes: "Every few minutes",
  monthly: "Once a month",
  custom: "Custom (cron)",
  addTime: "Add another time",
  runs: "Runs",
  removeTime: "Remove this time",
  onDay: "On day",
  skipped: "Months without this day are skipped.",
  at: "At",
  atMinute: "At minute",
  every: "Every",
  nMinutes: {
    one: "{count} minute",
    other: "{count} minutes",
  },
  from: "From",
  until: "Until",
  cronExpression: "Cron expression",
  cronHint: "minute hour day-of-month month weekday · {example} is weekdays at 07:00",
  everyDay: "Every day",
  weekdays: "Weekdays",
  weekends: "Weekends",
  on: "On",
  nextRuns: "Next runs ({timezone})",
});
