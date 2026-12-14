import type { Translation } from "@/i18n/i18n";
import type { configReferenceMessages } from "@/i18n/messages/config-reference";

export default {
  listOf: "Liste von {type}",
  items: "Einträgen",
  map: "Map",
  value: "Wert",
  findKey: "Schlüssel suchen",
  insertTitle: "Mit dem Standardwert in aios.yaml schreiben",
  insert: "einfügen",
  default: " · Standard ",
} satisfies Translation<typeof configReferenceMessages>;
