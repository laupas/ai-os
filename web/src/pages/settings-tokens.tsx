import { NewToken } from "@/components/new-token";
import { TokensList } from "@/components/tokens-list";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { useT } from "@/i18n/i18n";
import { settingsTokensMessages } from "@/i18n/messages/settings-tokens";
import { tokensListMessages } from "@/i18n/messages/tokens-list";

/** Tokens: make an API token, see and revoke one's own, and as an administrator
 * everyone's. A new token is shown once: ai-os keeps only its hash. */
export function TokensPanel() {
  const t = useT(settingsTokensMessages);
  const l = useT(tokensListMessages);
  return (
    <div className="max-w-3xl space-y-4">
      <NewToken />
      <Card>
        <CardHeader>
          <CardTitle>{t("mineTitle")}</CardTitle>
          <CardDescription>{t("mineDescription")}</CardDescription>
        </CardHeader>
        <CardContent>
          <TokensList heading={false} empty={l("none")} />
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>{t("allTitle")}</CardTitle>
          <CardDescription>{t("allDescription")}</CardDescription>
        </CardHeader>
        <CardContent>
          <TokensList all heading={false} empty={l("none")} />
        </CardContent>
      </Card>
    </div>
  );
}
