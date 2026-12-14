import { toast } from "sonner";
import { showLanguage, tr } from "@/i18n/i18n";
import { isLanguage, type Language } from "@/i18n/languages";
import { commonMessages } from "@/i18n/messages/common";
import { api, type Me } from "@/lib/api";

/** Once signed in: the account's language (its own, else the installation's) wins over
 * this browser's copy. */
export function applyAccountLanguage(me: Me) {
  if (isLanguage(me.language)) void showLanguage(me.language);
}

/** The caller's own choice, kept with their account: the console's language and the
 * one ai-os writes to them in. `null` goes back to the installation's. */
export async function saveMyLanguage(next: Language | null, fallback: Language): Promise<boolean> {
  try {
    await api("PUT", "/api/me/language", { language: next });
  } catch (e) {
    toast.error(tr(commonMessages)("notSavedToAccount", { error: (e as Error).message }));
    return false;
  }
  await showLanguage(next ?? fallback);
  return true;
}
