import { toast } from "sonner";
import { api } from "@/lib/api";
import { tr } from "@/i18n/i18n";
import { restartMessages } from "@/i18n/messages/restart";

/** Restarts ai-os and reloads the page once it answers again. */
export async function restartAiOs() {
  await api("POST", "/api/restart");
  toast(tr(restartMessages)("restarting"));
  const wait = async () => {
    try {
      await api("GET", "/api/me");
      location.reload();
    } catch {
      setTimeout(wait, 2000);
    }
  };
  setTimeout(wait, 3000);
}
