import { useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { locale, useT } from "@/i18n/i18n";
import { tokensListMessages } from "@/i18n/messages/tokens-list";
import { api } from "@/lib/api";

interface Token {
  id: string;
  kind: string;
  name: string;
  subject: string | null;
  read_only: boolean;
  created_at: string;
  expires_at: string | null;
  last_used_at: string | null;
  last_used_from: string;
  user?: string | null;
  made_by?: string | null;
}

const when = (iso: string) => new Date(iso).toLocaleString(locale(), { dateStyle: "medium", timeStyle: "short" });

/** The tokens that carry the caller's rights (or `userId`'s, or with `all` everyone's
 * and the runners', for an administrator): an API token, an embedded chat's frame, a
 * trigger's webhook. Never the token itself; each can be revoked. Renders nothing while
 * there are none, unless `empty` says what to show then. */
export function TokensList({ userId, all, heading = true, empty }: { userId?: string; all?: boolean; heading?: boolean; empty?: string }) {
  const t = useT(tokensListMessages);
  const queryClient = useQueryClient();
  const query = all ? "?all=1" : userId ? `?user=${encodeURIComponent(userId)}` : "";
  const key = ["tokens", all ? "all" : (userId ?? "me")];
  const { data } = useQuery({ queryKey: key, queryFn: () => api<{ tokens: Token[] }>("GET", `/api/tokens${query}`) });
  const revoke = async (id: string) => {
    try {
      await api("DELETE", `/api/tokens/${encodeURIComponent(id)}${query}`);
      toast.success(t("ended"));
      void queryClient.invalidateQueries({ queryKey: ["tokens"] });
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  if (!data) return null;
  if (data.tokens.length === 0) return empty ? <p className="text-xs text-muted-foreground">{empty}</p> : null;
  const label = (token: Token) => {
    const subject = token.subject ?? "";
    switch (token.kind) {
      case "api":
        return t("kindApi", { name: token.name });
      case "emb":
        return t("kindEmbed", { subject });
      case "trg":
        return t("kindTrigger", { subject });
      case "run":
        return t("kindRunner", { subject });
      case "join":
        return t("kindJoin", { subject });
      case "mcp":
        return t("kindMcp", { name: token.name });
      default:
        return t("kindOther", { name: token.name || token.kind });
    }
  };
  return (
    <div className="space-y-2">
      {heading ? <div className="text-sm font-medium">{t("heading")}</div> : null}
      {data.tokens.map((token) => (
        <div key={token.id} className="flex items-start gap-2 rounded-md border p-2 text-sm">
          <KeyRound className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-medium break-words">{label(token)}</span>
              {token.read_only ? <Badge variant="secondary">{t("readOnly")}</Badge> : null}
              {all ? <span className="text-xs text-muted-foreground">{token.user ? t("owner", { user: token.user }) : t("noOwner")}</span> : null}
              {token.made_by ? <Badge variant="outline">{t("madeBy", { user: token.made_by })}</Badge> : null}
            </div>
            <div className="text-xs text-muted-foreground">
              {token.last_used_from ? `${token.last_used_from} · ` : ""}
              {t("details", { created: when(token.created_at), used: token.last_used_at ? when(token.last_used_at) : t("never") })}
              {" · "}
              {token.expires_at ? t("expires", { expires: when(token.expires_at) }) : t("noEnd")}
            </div>
          </div>
          <Button size="sm" variant="ghost" onClick={() => void revoke(token.id)}>
            <Trash2 /> {t("end")}
          </Button>
        </div>
      ))}
    </div>
  );
}
