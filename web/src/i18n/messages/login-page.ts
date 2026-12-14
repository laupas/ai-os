import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/login-page.ts. */
export const loginPageMessages = defineMessages("login-page", {
  codeOnItsWay: "A code is on its way.",
  title: "Sign in to ai-os",
  pick: "Who are you?",
  sso: "With the account your organisation gave you.",
  code: "With your name or address; ai-os sends you a code on your chat.",
  password: "With your name or address and your console password.",
  nobody: "Nobody has a web account yet.",
  signInWith: "Sign in with {provider}",
  nameOrAddress: "Name or address",
  codeLabel: "Code",
  signIn: "Sign in",
  sendCode: "Send me a code",
  another: "Another name, or send again",
  passwordLabel: "Password",
});
