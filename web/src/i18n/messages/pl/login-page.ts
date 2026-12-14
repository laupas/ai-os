import type { Translation } from "@/i18n/i18n";
import type { loginPageMessages } from "@/i18n/messages/login-page";

export default {
  codeOnItsWay: "Kod jest już w drodze.",
  title: "Zaloguj się do ai-os",
  pick: "Kim jesteś?",
  sso: "Kontem, które dała Ci Twoja organizacja.",
  code: "Swoją nazwą lub adresem; ai-os wyśle Ci kod na Twój czat.",
  password: "Swoją nazwą lub adresem i hasłem do konsoli.",
  nobody: "Nikt nie ma jeszcze konta webowego.",
  signInWith: "Zaloguj się przez {provider}",
  nameOrAddress: "Nazwa lub adres",
  codeLabel: "Kod",
  signIn: "Zaloguj się",
  sendCode: "Wyślij mi kod",
  another: "Inna nazwa lub wyślij ponownie",
  passwordLabel: "Hasło",
} satisfies Translation<typeof loginPageMessages>;
