import type { Translation } from "@/i18n/i18n";
import type { duplicateButtonMessages } from "@/i18n/messages/duplicate-button";

export default {
  badName: "Un nome è fatto di lettere minuscole, cifre, - e _.",
  copied: "{name} è una copia di {original}.",
  title: "Duplica {original}",
  description: "Una copia di {original} con tutto ciò che contiene, con un nome proprio. In seguito non è collegata né a {original} né allo Store.",
  nameHint: "Lettere minuscole, cifre, - e _.",
  copying: "Copia in corso…",
} satisfies Translation<typeof duplicateButtonMessages>;
