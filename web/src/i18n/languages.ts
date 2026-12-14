/** The languages ai-os speaks: the console's, and the one it writes to a user in.
 * Keep in step with `aios/entities/users/language.py`. English is the source every
 * other is translated from. */
export const LANGUAGES = [
  { code: "en", label: "English" },
  { code: "de", label: "Deutsch" },
  { code: "fr", label: "Français" },
  { code: "it", label: "Italiano" },
  { code: "pl", label: "Polski" },
] as const;

export type Language = (typeof LANGUAGES)[number]["code"];

export const SOURCE: Language = "en";

export function isLanguage(value: unknown): value is Language {
  return LANGUAGES.some((l) => l.code === value);
}

/** Its own name, as people who speak it would look for it in a list. */
export function nativeName(code: Language): string {
  return LANGUAGES.find((l) => l.code === code)?.label ?? code;
}
