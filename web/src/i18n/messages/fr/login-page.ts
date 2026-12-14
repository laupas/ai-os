import type { Translation } from "@/i18n/i18n";
import type { loginPageMessages } from "@/i18n/messages/login-page";

export default {
  codeOnItsWay: "Un code est en route.",
  title: "Se connecter à ai-os",
  pick: "Qui êtes-vous ?",
  sso: "Avec le compte que votre organisation vous a donné.",
  code: "Avec votre nom ou votre adresse ; ai-os vous envoie un code dans votre chat.",
  password: "Avec votre nom ou votre adresse et votre mot de passe de la console.",
  nobody: "Personne n'a encore de compte web.",
  signInWith: "Se connecter avec {provider}",
  nameOrAddress: "Nom ou adresse",
  codeLabel: "Code",
  signIn: "Se connecter",
  sendCode: "M'envoyer un code",
  another: "Un autre nom, ou renvoyer",
  passwordLabel: "Mot de passe",
} satisfies Translation<typeof loginPageMessages>;
