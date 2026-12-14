import type { Translation } from "@/i18n/i18n";
import type { duplicateButtonMessages } from "@/i18n/messages/duplicate-button";

export default {
  badName: "Nazwa składa się z małych liter, cyfr, - i _.",
  copied: "{name} jest kopią {original}.",
  title: "Duplikuj {original}",
  description: "Kopia {original} ze wszystkim, co zawiera, pod własną nazwą. Potem nie jest powiązana ani z {original}, ani ze Sklepem.",
  nameHint: "Małe litery, cyfry, - i _.",
  copying: "Kopiowanie…",
} satisfies Translation<typeof duplicateButtonMessages>;
