import { KeyRound } from "lucide-react";
import { useState } from "react";
import { NewToken } from "@/components/new-token";
import { TokensList } from "@/components/tokens-list";
import { Button } from "@/components/ui/button";
import { useT } from "@/i18n/i18n";
import { tokensListMessages } from "@/i18n/messages/tokens-list";

/** The caller's own tokens, always with a heading (and "No tokens." while there are
 * none), and a way to make an API token: for everyone, not only those who see the
 * Settings page. */
export function OwnTokens() {
  const t = useT(tokensListMessages);
  const [making, setMaking] = useState(false);
  return (
    <div className="space-y-2">
      <div className="text-sm font-medium">{t("heading")}</div>
      <TokensList heading={false} empty={t("none")} />
      {making ? (
        <NewToken onDone={() => setMaking(false)} />
      ) : (
        <Button size="sm" variant="outline" onClick={() => setMaking(true)}>
          <KeyRound /> {t("newToken")}
        </Button>
      )}
    </div>
  );
}
