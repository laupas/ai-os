import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Send, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { ErrorBox, Loading } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { settingsMailMessages } from "@/i18n/messages/settings-mail";
import { api, type HeldMail } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";

/** Mail held for an administrator, inside the mail channel's card in Settings →
 * Channels. Only who sent it and why is shown, never the mail itself. */
export function HeldMails() {
  const t = useT(settingsMailMessages);
  const c = useT(commonMessages);
  const confirm = useConfirm();
  const queryClient = useQueryClient();
  const { data, isLoading, error } = useQuery({
    queryKey: ["held-mail"],
    queryFn: () => api<HeldMail[]>("GET", "/api/mail/held"),
  });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["held-mail"] });
  const release = async (held: HeldMail) => {
    try {
      await api("POST", `/api/mail/held/${encodeURIComponent(held.id)}/release`);
      toast.success(t("released"));
      setTimeout(refresh, 1500);
    } catch (e) {
      toast.error(String(e));
    }
  };
  const remove = async (held: HeldMail) => {
    if (!(await confirm({ title: t("deleteTitle"), body: t("deleteBody"), action: c("delete"), destructive: true }))) return;
    try {
      await api("DELETE", `/api/mail/held/${encodeURIComponent(held.id)}`);
      refresh();
    } catch (e) {
      toast.error(String(e));
    }
  };
  return (
    <div className="space-y-2 border-t pt-4">
      <div className="text-sm font-medium">{t("held")}</div>
      <p className="text-xs text-muted-foreground">{t("heldHint")}</p>
      {data.length ? (
        data.map((h) => (
          <div key={h.id} className="flex items-start gap-3 rounded-lg border p-3">
            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="truncate font-medium">{h.sender || "?"}</span>
                <Badge variant="secondary">{t(h.reason)}</Badge>
                <span className="text-xs text-muted-foreground">{new Date(h.received_at).toLocaleString()}</span>
              </div>
              <div className="truncate text-sm">{h.subject}</div>
              {h.detail ? <div className="truncate text-xs text-muted-foreground">{h.detail}</div> : null}
            </div>
            <Button size="sm" variant="outline" title={t("releaseHint")} onClick={() => release(h)}>
              <Send /> {t("release")}
            </Button>
            <Button size="icon-sm" variant="ghost" title={c("delete")} aria-label={c("delete")} onClick={() => remove(h)}>
              <Trash2 />
            </Button>
          </div>
        ))
      ) : (
        <p className="text-sm text-muted-foreground">{t("noHeld")}</p>
      )}
    </div>
  );
}
