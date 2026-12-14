import type { Translation } from "@/i18n/i18n";
import type { configReferenceMessages } from "@/i18n/messages/config-reference";

export default {
  listOf: "lista {type}",
  items: "elementów",
  map: "mapa",
  value: "wartość",
  findKey: "Znajdź klucz",
  insertTitle: "Wpisz go do aios.yaml z wartością domyślną",
  insert: "wstaw",
  default: " · domyślnie ",
} satisfies Translation<typeof configReferenceMessages>;
