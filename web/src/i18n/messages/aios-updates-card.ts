import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/aios-updates-card.ts. */
export const aiosUpdatesCardMessages = defineMessages("aios-updates-card", {
  savedCommitted: "Saved and committed. Applies at once.",
  isAvailable: "ai-os {version} is available.",
  upToDateToast: "ai-os is up to date.",
  title: "ai-os updates",
  description: "Asks GitHub for the newest ai-os and tells the owners (Slack, Teams) once per version. It does not update by itself: ai-os cannot replace its own container.",
  checkNow: "Check now",
  thisIs: "This is {version}.",
  badgeAvailable: "{version} is available",
  upToDate: "up to date",
  notChecked: "not checked",
  whatIsNew: "What is new",
  toUpdate: "To update: {command}",
  next: "next {when}",
  notScheduled: "not scheduled",
  lastChecked: "last checked {when}",
  onSchedule: "Check on a schedule",
  repository: "Repository",
  repositoryHint: "owner/name on GitHub: its newest release, or the version on its default branch. A fork names its own.",
  howUpdated: "How this installation is updated",
  howUpdatedHint: "Optional; told with the news.",
});
