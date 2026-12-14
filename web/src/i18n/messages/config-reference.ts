import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/config-reference.ts. */
export const configReferenceMessages = defineMessages("config-reference", {
  listOf: "list of {type}",
  items: "items",
  map: "map",
  value: "value",
  findKey: "Find a key",
  insertTitle: "Write it into aios.yaml with its default",
  insert: "insert",
  default: " · default ",
});
