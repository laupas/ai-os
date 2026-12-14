import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/schema-form.ts. */
export const schemaFormMessages = defineMessages("schema-form", {
  noChoices: "No choices to offer: {error}",
  lockedTitle: "Only changed here, by an administrator; agents cannot",
  locked: "locked for agents",
  backToDefault: "Back to the default",
  reset: "Reset {name}",
  default: "default",
  defaultWith: "default ({value})",
  notSet: "not set",
  configure: "Configure",
  editOnJson: "Edit this one on the JSON tab.",
  onePerLine: "one per line",
  defaultMap: "Default: {entries}",
  key: "key",
  value: "value",
  change: "Change",
});
