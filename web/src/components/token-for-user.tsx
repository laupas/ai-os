import { KeyRound } from "lucide-react";
import { useState } from "react";
import { NewToken } from "@/components/new-token";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { useT } from "@/i18n/i18n";
import { settingsTokensMessages } from "@/i18n/messages/settings-tokens";

/** An administrator makes an API or MCP token for `user`, in a dialog of its own:
 * the token carries that user's rights, and it is shown once, like one's own. */
export function TokenForUser({ user }: { user: { id: string; name: string } }) {
  const t = useT(settingsTokensMessages);
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button type="button" size="sm" variant="outline" className="mt-2" onClick={() => setOpen(true)}>
        <KeyRound /> {t("newForButton")}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="border-0 bg-transparent p-0 shadow-none sm:border-0">
          <DialogTitle className="sr-only">{t("newForTitle", { user: user.name })}</DialogTitle>
          <NewToken user={user} onDone={() => setOpen(false)} />
        </DialogContent>
      </Dialog>
    </>
  );
}
