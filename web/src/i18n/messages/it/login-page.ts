import type { Translation } from "@/i18n/i18n";
import type { loginPageMessages } from "@/i18n/messages/login-page";

export default {
  codeOnItsWay: "Un codice è in arrivo.",
  title: "Accedi ad ai-os",
  pick: "Chi sei?",
  sso: "Con l'account che ti ha dato la tua organizzazione.",
  code: "Con il tuo nome o indirizzo; ai-os ti manda un codice nella tua chat.",
  password: "Con il tuo nome o indirizzo e la password della console.",
  nobody: "Nessuno ha ancora un account web.",
  signInWith: "Accedi con {provider}",
  nameOrAddress: "Nome o indirizzo",
  codeLabel: "Codice",
  signIn: "Accedi",
  sendCode: "Mandami un codice",
  another: "Un altro nome, o invia di nuovo",
  passwordLabel: "Password",
} satisfies Translation<typeof loginPageMessages>;
