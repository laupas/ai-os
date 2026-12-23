import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Fingerprint, Loader2, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Hint, Input } from "@/components/ui/input";
import { useConfirm } from "@/lib/confirm";
import { useT } from "@/i18n/i18n";
import { accountBoxMessages } from "@/i18n/messages/account-box";
import { api, type Passkey } from "@/lib/api";
import { createPasskey, passkeysSupported } from "@/lib/webauthn";

/** One's own passkeys for the passkey login: add one from this device, remove any. */
export function OwnPasskeys() {
  const t = useT(accountBoxMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const { data } = useQuery({ queryKey: ["me-passkeys"], queryFn: () => api<{ available: boolean; passkeys: Passkey[] }>("GET", "/api/me/passkeys") });
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  if (!data) return null;
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["me-passkeys"] });
  const add = async () => {
    setBusy(true);
    try {
      const options = await api<Record<string, unknown>>("POST", "/api/me/passkeys/options");
      const credential = await createPasskey(options);
      await api("POST", "/api/me/passkeys", { name, credential });
      toast.success(t("passkeyAdded"));
      setName("");
      void refresh();
    } catch (e) {
      if ((e as Error).name !== "NotAllowedError") toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const remove = async (p: Passkey) => {
    if (!(await confirm({ title: t("passkeyRemoveTitle", { name: p.name }), body: t("passkeyRemoveBody"), action: t("totpRemove"), destructive: true }))) return;
    try {
      await api("DELETE", `/api/me/passkeys/${encodeURIComponent(p.id)}`);
      void refresh();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const date = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString() : t("passkeyNever"));
  return (
    <div className="space-y-3 border-t pt-3">
      <div className="flex items-center gap-2 text-sm font-medium">
        <Fingerprint className="size-4" /> {t("passkeysTitle")}
      </div>
      <Hint>{t("passkeysHint")}</Hint>
      {data.passkeys.length ? (
        <ul className="divide-y rounded-lg border text-sm">
          {data.passkeys.map((p) => (
            <li key={p.id} className="flex items-center gap-2 p-2">
              <div className="min-w-0 flex-1">
                <div className="truncate font-medium">{p.name}</div>
                <div className="text-xs text-muted-foreground">{t("passkeyDates", { added: date(p.created_at), used: date(p.last_used_at) })}</div>
              </div>
              <Button size="sm" variant="ghost" className="text-destructive" onClick={() => void remove(p)} aria-label={t("totpRemove")}>
                <Trash2 />
              </Button>
            </li>
          ))}
        </ul>
      ) : null}
      {!data.available ? (
        <Hint>{t("passkeyNoAddress")}</Hint>
      ) : !passkeysSupported() ? (
        <Hint>{t("passkeyUnsupported")}</Hint>
      ) : (
        <form
          className="flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            void add();
          }}
        >
          <Input className="min-w-0 flex-1" placeholder={t("passkeyNamePlaceholder")} value={name} onChange={(e) => setName(e.target.value)} />
          <Button type="submit" size="sm" variant="outline" disabled={busy}>
            {busy ? <Loader2 className="animate-spin" /> : <Plus />} {t("passkeyAdd")}
          </Button>
        </form>
      )}
    </div>
  );
}
