import type { Translation } from "@/i18n/i18n";
import type { accountBoxMessages } from "@/i18n/messages/account-box";

export default {
  appearanceLink: "Paramètres personnels",
  appearanceLinkTitle: "Paramètres personnels : mode, thème de couleur, langue et où ai-os vous joint",
  password: "Mot de passe",
  browsers: "Navigateurs",
  signOut: "Se déconnecter",
  versionTitle: "La version d'ai-os et le commit à partir duquel elle a été construite",
  available: "{version} disponible",
  browsersTitle: "Où vous êtes connecté",
  browsersDescription: "Déconnectez un navigateur que vous n'utilisez plus, ou tous sauf celui-ci.",
  appearance: "Apparence",
  themeSystem: "Comme l'appareil",
  themeLight: "Clair",
  themeDark: "Sombre",
  passwordChanged: "Mot de passe modifié. Les autres navigateurs sont déconnectés.",
  changeTitle: "Changer votre mot de passe",
  changeDescription: "Pour vous connecter à cette console. Au moins 8 caractères.",
  currentPassword: "Mot de passe actuel",
  newPassword: "Nouveau mot de passe",
  again: "Confirmation",
  notSame: "Pas identique.",
  change: "Modifier",
} satisfies Translation<typeof accountBoxMessages>;
