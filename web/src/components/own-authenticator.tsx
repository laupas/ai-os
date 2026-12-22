import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Loader2, ShieldCheck, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Hint, Input, Label } from "@/components/ui/input";
import { useT } from "@/i18n/i18n";
import { accountBoxMessages } from "@/i18n/messages/account-box";
import { api, type TotpSetup, type TotpState } from "@/lib/api";

type Action = "setup" | "recovery" | "remove";

/** One's own authenticator app for the password login: set it up, new recovery codes, remove it. With an app, each asks for a code from it first. */
export function OwnAuthenticator() {
  const t = useT(accountBoxMessages);
  const queryClient = useQueryClient();
  const { data } = useQuery({ queryKey: ["me-totp"], queryFn: () => api<TotpState>("GET", "/api/me/totp") });
  const [action, setAction] = useState<Action | null>(null);
  const [setup, setSetup] = useState<TotpSetup | null>(null);
  const [code, setCode] = useState("");
  const [codes, setCodes] = useState<string[] | null>(null);
  const [busy, setBusy] = useState(false);
  if (!data) return null;
  const reset = () => {
    setAction(null);
    setSetup(null);
    setCode("");
    void queryClient.invalidateQueries({ queryKey: ["me-totp"] });
  };
  const run = async () => {
    setBusy(true);
    try {
      if (setup) {
        const r = await api<{ recovery_codes: string[] }>("POST", "/api/me/totp/confirm", { code });
        setCodes(r.recovery_codes);
        reset();
      } else if (action === "setup") {
        setSetup(await api<TotpSetup>("POST", "/api/me/totp/start", { code }));
        setCode("");
      } else if (action === "recovery") {
        const r = await api<{ recovery_codes: string[] }>("POST", "/api/me/totp/recovery", { code });
        setCodes(r.recovery_codes);
        reset();
      } else if (action === "remove") {
        await api("DELETE", "/api/me/totp", { code });
        toast.success(t("totpRemoved"));
        reset();
      }
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  // Without an app, setting one up needs no code first.
  const start = (a: Action) => {
    setAction(a);
    setCode("");
    if (a === "setup" && !data.enabled) {
      setBusy(true);
      api<TotpSetup>("POST", "/api/me/totp/start", {})
        .then(setSetup)
        .catch((e: Error) => toast.error(e.message))
        .finally(() => setBusy(false));
    }
  };

  return (
    <div className="space-y-3 border-t pt-3">
      <div className="flex items-center gap-2 text-sm font-medium">
        <ShieldCheck className="size-4" /> {t("totpTitle")}
      </div>
      <Hint>{data.enabled ? t("totpOn", { left: String(data.recovery_left) }) : t("totpOff")}</Hint>
      {codes ? (
        <div className="space-y-2">
          <p className="text-sm">{t("totpCodes")}</p>
          <ul className="grid grid-cols-2 gap-1 rounded-lg bg-muted/60 p-3 font-mono text-sm">
            {codes.map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ul>
          <Button size="sm" variant="outline" onClick={() => setCodes(null)}>
            {t("totpSaved")}
          </Button>
        </div>
      ) : action ? (
        <form
          className="space-y-3"
          onSubmit={(e) => {
            e.preventDefault();
            void run();
          }}
        >
          {setup ? (
            <div className="space-y-2">
              <p className="text-sm">{t("totpScan")}</p>
              <img src={setup.qr} alt={t("totpQrAlt")} className="mx-auto size-44 rounded bg-white p-1" />
              <p className="text-xs text-muted-foreground">
                {t("totpKey")} <code className="break-all font-mono">{setup.secret}</code>
              </p>
            </div>
          ) : (
            <p className="text-sm">{t("totpProve")}</p>
          )}
          {setup || data.enabled ? (
            <Label>
              {t("totpCode")}
              <Input autoFocus autoComplete="one-time-code" className="font-mono tracking-widest" value={code} onChange={(e) => setCode(e.target.value)} />
            </Label>
          ) : null}
          <div className="flex gap-2">
            <Button type="submit" size="sm" disabled={busy || !code.trim()}>
              {busy ? <Loader2 className="animate-spin" /> : null} {t("totpConfirm")}
            </Button>
            <Button type="button" size="sm" variant="ghost" onClick={reset}>
              {t("totpCancel")}
            </Button>
          </div>
        </form>
      ) : (
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" disabled={busy} onClick={() => start("setup")}>
            {busy ? <Loader2 className="animate-spin" /> : <ShieldCheck />} {data.enabled ? t("totpReplace") : t("totpSetUp")}
          </Button>
          {data.enabled ? (
            <>
              <Button size="sm" variant="outline" onClick={() => start("recovery")}>
                {t("totpNewCodes")}
              </Button>
              <Button size="sm" variant="ghost" onClick={() => start("remove")}>
                <Trash2 /> {t("totpRemove")}
              </Button>
            </>
          ) : null}
        </div>
      )}
    </div>
  );
}
