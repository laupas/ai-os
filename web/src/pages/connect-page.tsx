import { useMutation, useQuery } from "@tanstack/react-query";
import { CheckCircle2, Link2, Loader2 } from "lucide-react";
import { useEffect, useState } from "react";
import { ErrorBox } from "@/components/page";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useT } from "@/i18n/i18n";
import { connectPageMessages } from "@/i18n/messages/connect-page";

interface Handoff {
  embed: string;
  title: string;
  agent: string;
  allowed_origins: string[];
}

/** Signs an embedded chat's frame in: opened by the frame in a window of its own,
 * after the console's own sign-in. The user types the code the frame shows (this
 * page never shows it, so a link someone sent is not enough); the frame then gets a
 * session for that one chat. */
export function ConnectPage({ embed = "", handoff = "" }: { embed?: string; handoff?: string }) {
  const t = useT(connectPageMessages);
  const path = `/api/embeds/${encodeURIComponent(embed)}/handoffs/${encodeURIComponent(handoff)}`;
  const info = useQuery({ queryKey: ["handoff", path], queryFn: () => api<Handoff>("GET", path), retry: false });
  const [code, setCode] = useState("");
  const confirm = useMutation({ mutationFn: () => api("POST", path, { code }) });
  useEffect(() => {
    if (!confirm.isSuccess) return;
    const timer = window.setTimeout(() => window.close(), 1500);
    return () => window.clearTimeout(timer);
  }, [confirm.isSuccess]);
  return (
    <div className="flex min-h-dvh items-center justify-center p-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Link2 className="size-5" /> {t("title")}
          </CardTitle>
          <CardDescription>{t("warning")}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {info.isLoading ? <Loader2 className="size-5 animate-spin" /> : null}
          {info.error ? <ErrorBox error={info.error} /> : null}
          {info.data && !confirm.isSuccess ? (
            <>
              <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
                <dt className="text-muted-foreground">{t("chat")}</dt>
                <dd className="font-medium">{info.data.title}</dd>
                <dt className="text-muted-foreground">{t("shownOn")}</dt>
                <dd className="break-all">{info.data.allowed_origins.join(", ")}</dd>
              </dl>
              <form
                className="space-y-3"
                onSubmit={(e) => {
                  e.preventDefault();
                  confirm.mutate();
                }}
              >
                <label className="block space-y-1 text-sm">
                  <span className="text-muted-foreground">{t("codeLabel")}</span>
                  <Input
                    value={code}
                    onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 4))}
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    autoFocus
                    className="text-center font-mono text-2xl tracking-[0.3em]"
                    aria-label={t("code")}
                  />
                </label>
                {confirm.error ? <ErrorBox error={confirm.error} /> : null}
                <Button type="submit" className="w-full" disabled={confirm.isPending || code.length !== 4}>
                  {confirm.isPending ? <Loader2 className="animate-spin" /> : null} {t("signIn")}
                </Button>
              </form>
            </>
          ) : null}
          {confirm.isSuccess ? (
            <p className="flex items-center gap-2 text-sm">
              <CheckCircle2 className="size-5 text-success" /> {t("done")}
            </p>
          ) : null}
        </CardContent>
      </Card>
    </div>
  );
}
