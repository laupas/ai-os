import type { Translation } from "@/i18n/i18n";
import type { duplicateButtonMessages } from "@/i18n/messages/duplicate-button";

export default {
  badName: "Un nom se compose de minuscules, de chiffres, de - et de _.",
  copied: "{name} est une copie de {original}.",
  title: "Dupliquer {original}",
  description: "Une copie de {original} avec tout ce qu'il contient, sous un nom propre. Elle n'est ensuite liée ni à {original}, ni au Store.",
  nameHint: "Minuscules, chiffres, - et _.",
  copying: "Copie…",
} satisfies Translation<typeof duplicateButtonMessages>;
