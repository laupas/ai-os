import { KeyRound, Loader2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { ErrorBox } from "@/components/page";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { href } from "@/lib/router";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { connectorSignInPageMessages } from "@/i18n/messages/connector-sign-in-page";

/** Where an agent's sign-in link leads (#/sign-in/<connector>/<conversation>): signs
 * the user in to the connector with their own account straight away. The server
 * then sends the browser to that conversation, which goes on by itself. */
export function ConnectorSignInPage({ connector = "", conversation = "" }: { connector?: string; conversation?: string }) {
  const t = useT(connectorSignInPageMessages);
  const tc = useT(commonMessages);
  const [error, setError] = useState<Error | null>(null);
  const started = useRef(false);
  const start = async () => {
    setError(null);
    const query = new URLSearchParams({ account: "mine", ...(conversation ? { conversation } : {}) });
    try {
      const { url } = await api<{ url: string }>("POST", `/api/connectors/${encodeURIComponent(connector)}/sign-in?${query}`);
      window.location.assign(url);
    } catch (e) {
      setError(e as Error);
    }
  };
  useEffect(() => {
    if (started.current || !connector) return;
    started.current = true; // once, also under React's double effects
    void start();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [connector]);
  return (
    <div className="flex min-h-dvh items-center justify-center p-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <KeyRound className="size-5" /> {t("title", { connector })}
          </CardTitle>
          <CardDescription>{t("description")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {error ? (
            <>
              <ErrorBox error={error} />
              <div className="flex gap-2">
                <Button onClick={() => void start()}>{tc("retry")}</Button>
                <Button variant="outline" asChild>
                  <a href={href("connectors")}>{t("connectors")}</a>
                </Button>
              </div>
            </>
          ) : (
            <p className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="size-4 animate-spin" /> {t("opening")}
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
