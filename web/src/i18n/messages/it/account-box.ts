import type { Translation } from "@/i18n/i18n";
import type { accountBoxMessages } from "@/i18n/messages/account-box";

export default {
  appearanceLink: "Impostazioni personali",
  appearanceLinkTitle: "Impostazioni personali: modalità, tema di colore, lingua e dove ai-os ti raggiunge",
  password: "Password",
  browsers: "Browser",
  signOut: "Esci",
  versionTitle: "La versione di ai-os e il commit da cui è stata creata",
  available: "{version} disponibile",
  browsersTitle: "Dove hai effettuato l'accesso",
  browsersDescription: "Disconnetti un browser che non usi più, o tutti tranne questo.",
  appearance: "Aspetto",
  themeSystem: "Come il dispositivo",
  themeLight: "Chiara",
  themeDark: "Scura",
  passwordChanged: "Password cambiata. Gli altri browser sono stati disconnessi.",
  changeTitle: "Cambia la tua password",
  changeDescription: "Per accedere a questa console. Almeno 8 caratteri.",
  currentPassword: "Password attuale",
  newPassword: "Nuova password",
  again: "Ripeti",
  notSame: "Non coincide.",
  change: "Cambia",
} satisfies Translation<typeof accountBoxMessages>;
