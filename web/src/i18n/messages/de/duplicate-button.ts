import type { Translation } from "@/i18n/i18n";
import type { duplicateButtonMessages } from "@/i18n/messages/duplicate-button";

export default {
  badName: "Ein Name besteht aus Kleinbuchstaben, Ziffern, - und _.",
  copied: "{name} ist eine Kopie von {original}.",
  title: "{original} duplizieren",
  description: "Eine Kopie von {original} mit allem, was es hat, unter einem eigenen Namen. Danach ist sie weder mit {original} noch mit dem Store verknüpft.",
  nameHint: "Kleinbuchstaben, Ziffern, - und _.",
  copying: "Wird kopiert…",
} satisfies Translation<typeof duplicateButtonMessages>;
