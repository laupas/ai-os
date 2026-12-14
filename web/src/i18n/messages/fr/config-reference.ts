import type { Translation } from "@/i18n/i18n";
import type { configReferenceMessages } from "@/i18n/messages/config-reference";

export default {
  listOf: "liste de {type}",
  items: "éléments",
  map: "map",
  value: "valeur",
  findKey: "Trouver une clé",
  insertTitle: "L'écrire dans aios.yaml avec sa valeur par défaut",
  insert: "insérer",
  default: " · par défaut ",
} satisfies Translation<typeof configReferenceMessages>;
