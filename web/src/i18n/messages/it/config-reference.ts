import type { Translation } from "@/i18n/i18n";
import type { configReferenceMessages } from "@/i18n/messages/config-reference";

export default {
  listOf: "lista di {type}",
  items: "elementi",
  map: "mappa",
  value: "valore",
  findKey: "Trova una chiave",
  insertTitle: "Scrivila in aios.yaml con il suo valore predefinito",
  insert: "inserisci",
  default: " · predefinito ",
} satisfies Translation<typeof configReferenceMessages>;
