import { defineMessages } from "@/i18n/i18n";

/** English, the source. The other languages are in ./<language>/account-box.ts. */
export const accountBoxMessages = defineMessages("account-box", {
  appearanceLink: "Your settings",
  appearanceLinkTitle: "Your settings: mode, colour theme, language and where ai-os reaches you",
  password: "Password",
  browsers: "Browsers",
  signOut: "Sign out",
  versionTitle: "The ai-os version and the commit it was built from",
  available: "{version} available",
  browsersTitle: "Where you are signed in",
  browsersDescription: "Sign out a browser you no longer use, or all but this one.",
  appearance: "Appearance",
  themeSystem: "Like the device",
  themeLight: "Light",
  themeDark: "Dark",
  passwordChanged: "Password changed. Other browsers are signed out.",
  changeTitle: "Change your password",
  changeDescription: "For signing in to this console. At least 8 characters.",
  currentPassword: "Current password",
  newPassword: "New password",
  again: "Again",
  notSame: "Not the same.",
  change: "Change",
});
