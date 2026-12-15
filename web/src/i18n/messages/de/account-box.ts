import type { Translation } from "@/i18n/i18n";
import type { accountBoxMessages } from "@/i18n/messages/account-box";

export default {
  appearanceLink: "Persönliche Einstellungen",
  appearanceLinkTitle: "Persönliche Einstellungen: Modus, Farbthema, Sprache und wo ai-os dich erreicht",
  password: "Passwort",
  browsers: "Browser",
  signOut: "Abmelden",
  versionTitle: "Die ai-os-Version und der Commit, aus dem sie gebaut wurde",
  available: "{version} verfügbar",
  browsersTitle: "Wo du angemeldet bist",
  browsersDescription: "Melde einen Browser ab, den du nicht mehr nutzt, oder alle ausser diesem.",
  appearance: "Darstellung",
  themeSystem: "Wie das Gerät",
  themeLight: "Hell",
  themeDark: "Dunkel",
  passwordChanged: "Passwort geändert. Andere Browser sind abgemeldet.",
  changeTitle: "Passwort ändern",
  changeDescription: "Zum Anmelden an dieser Konsole. Mindestens 8 Zeichen.",
  currentPassword: "Aktuelles Passwort",
  newPassword: "Neues Passwort",
  again: "Wiederholen",
  notSame: "Nicht gleich.",
  change: "Ändern",
} satisfies Translation<typeof accountBoxMessages>;
