import { useQueryClient } from "@tanstack/react-query";
import { Copy, KeyRound } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { CheckRow } from "@/components/ui/checkbox";
import { Input, Label, NativeSelect } from "@/components/ui/input";
import { useT } from "@/i18n/i18n";
import { settingsTokensMessages } from "@/i18n/messages/settings-tokens";
import { api } from "@/lib/api";
import { can, useMe } from "@/lib/use-me";

const DAYS = [30, 90, 365] as const;
type Kind = "api" | "mcp";

/** A command or address with a copy button. */
function Copyable({ text }: { text: string }) {
  const t = useT(settingsTokensMessages);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      toast.success(t("copied"));
    } catch {
      toast.error(t("copyFailed"));
    }
  };
  return (
    <div className="flex items-start gap-2">
      <pre className="min-w-0 flex-1 rounded-md border bg-muted/40 p-3 font-mono text-xs break-all whitespace-pre-wrap select-all">{text}</pre>
      <Button type="button" size="icon" variant="outline" onClick={copy} aria-label={t("copied")}>
        <Copy />
      </Button>
    </div>
  );
}

/** Makes an API or MCP token for the caller, or as an administrator for `user`, and
 * shows it once, with how to use it: ai-os keeps only its hash. `onDone` is called
 * when the shown token is dismissed. */
export function NewToken({ onDone, user }: { onDone?: () => void; user?: { id: string; name: string } } = {}) {
  const t = useT(settingsTokensMessages);
  const queryClient = useQueryClient();
  const { data: me } = useMe();
  // For someone else ai-os decides whether they have the mcp right.
  const mcpAllowed = user ? true : can(me, "mcp");
  const [kind, setKind] = useState<Kind>("api");
  const [name, setName] = useState("");
  const [days, setDays] = useState<(typeof DAYS)[number]>(90);
  const [readOnly, setReadOnly] = useState(false);
  const [busy, setBusy] = useState(false);
  const [made, setMade] = useState<{ token: string; kind: Kind } | null>(null);
  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    e.stopPropagation(); // in a dialog over a form, the submit must not reach that form
    setBusy(true);
    try {
      const r = await api<{ token: string }>("POST", "/api/tokens", { kind, name: name.trim(), days, read_only: kind === "api" && readOnly, user_id: user?.id });
      setMade({ token: r.token, kind });
      setName("");
      setReadOnly(false);
      void queryClient.invalidateQueries({ queryKey: ["tokens"] });
    } catch (err) {
      toast.error((err as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const address = `${window.location.origin}/mcp`;
  return (
    <Card>
      <CardHeader>
        <CardTitle>{user ? (made ? t("shownOnceForTitle", { user: user.name }) : t("newForTitle", { user: user.name })) : made ? t("shownOnceTitle") : t("newTitle")}</CardTitle>
        <CardDescription>{made ? t("shownOnce") : user ? t("newForDescription", { user: user.name }) : t("newDescription")}</CardDescription>
      </CardHeader>
      <CardContent>
        {made ? (
          <div className="space-y-3">
            <Copyable text={made.token} />
            {made.kind === "mcp" ? (
              <>
                <div className="text-sm">{t("mcpUsage")}</div>
                <Copyable text={`claude mcp add --transport http ai-os ${address} --header "Authorization: Bearer ${made.token}"`} />
                <div className="text-sm">{t("mcpOther")}</div>
                <Copyable text={address} />
              </>
            ) : (
              <>
                <div className="text-sm">{t("usage")}</div>
                <Copyable text={`Authorization: Bearer ${made.token}`} />
              </>
            )}
            <Button
              type="button"
              onClick={() => {
                setMade(null);
                onDone?.();
              }}
            >
              {t("done")}
            </Button>
          </div>
        ) : (
          <form className="space-y-3" onSubmit={create}>
            {mcpAllowed ? (
              <Label>
                {t("kindLabel")}
                <NativeSelect value={kind} onChange={(e) => setKind(e.target.value as Kind)}>
                  <option value="api">{t("kindApiOption")}</option>
                  <option value="mcp">{t("kindMcpOption")}</option>
                </NativeSelect>
              </Label>
            ) : null}
            <Label>
              {t("name")}
              <Input value={name} maxLength={80} onChange={(e) => setName(e.target.value)} placeholder={t("namePlaceholder")} />
            </Label>
            <Label>
              {t("validity")}
              <NativeSelect value={days} onChange={(e) => setDays(Number(e.target.value) as (typeof DAYS)[number])}>
                {DAYS.map((d) => (
                  <option key={d} value={d}>
                    {t("days", { count: d })}
                  </option>
                ))}
              </NativeSelect>
            </Label>
            {kind === "api" ? <CheckRow label={t("readOnly")} hint={t("readOnlyHint")} checked={readOnly} onChange={setReadOnly} /> : null}
            <Button type="submit" disabled={busy || !name.trim()}>
              <KeyRound /> {t("create")}
            </Button>
          </form>
        )}
      </CardContent>
    </Card>
  );
}
