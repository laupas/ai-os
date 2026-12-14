import type { Translation } from "@/i18n/i18n";
import type { loginPageMessages } from "@/i18n/messages/login-page";

export default {
  codeOnItsWay: "Ein Code ist unterwegs.",
  title: "Bei ai-os anmelden",
  pick: "Wer bist du?",
  sso: "Mit dem Konto, das dir deine Organisation gegeben hat.",
  code: "Mit deinem Namen oder deiner Adresse; ai-os schickt dir einen Code in deinen Chat.",
  password: "Mit deinem Namen oder deiner Adresse und deinem Konsolen-Passwort.",
  nobody: "Noch niemand hat ein Web-Konto.",
  signInWith: "Mit {provider} anmelden",
  nameOrAddress: "Name oder Adresse",
  codeLabel: "Code",
  signIn: "Anmelden",
  sendCode: "Schick mir einen Code",
  another: "Anderer Name, oder nochmals senden",
  passwordLabel: "Passwort",
} satisfies Translation<typeof loginPageMessages>;
