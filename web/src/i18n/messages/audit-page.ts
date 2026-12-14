import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/audit-page.ts. */
export const auditPageMessages = defineMessages("audit-page", {
  title: "Audit",
  description: "Who changed what, and when. Configuration in the git repository is read from its history, including commits made on the host.",
  reload: "Reload",
  noun: "entries",
  areas: "areas",
  actions: "actions",
  people: "people",
  empty: "Nothing recorded yet.",
  created: "created",
  changed: "changed",
  deleted: "deleted",
  performed: "performed",
});
