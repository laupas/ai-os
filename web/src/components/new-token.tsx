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

const DAYS = [30, 90, 365] as const;

/** Makes an API token for the caller and shows it once: ai-os keeps only its hash.
 * `onDone` is called when the shown token is dismissed. */
export function NewToken({ onDone }: { onDone?: () => void } = {}) {
  const t = useT(settingsTokensMessages);
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [days, setDays] = useState<(typeof DAYS)[number]>(90);
  const [readOnly, setReadOnly] = useState(false);
  const [busy, setBusy] = useState(false);
  const [made, setMade] = useState<string | null>(null);
  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await api<{ token: string }>("POST", "/api/tokens", { name: name.trim(), days, read_only: readOnly });
      setMade(r.token);
      setName("");
      setReadOnly(false);
      void queryClient.invalidateQueries({ queryKey: ["tokens"] });
    } catch (err) {
      toast.error((err as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(made ?? "");
      toast.success(t("copied"));
    } catch {
      toast.error(t("copyFailed"));
    }
  };
  return (
    <Card>
      <CardHeader>
        <CardTitle>{made ? t("shownOnceTitle") : t("newTitle")}</CardTitle>
        <CardDescription>{made ? t("shownOnce") : t("newDescription")}</CardDescription>
      </CardHeader>
      <CardContent>
        {made ? (
          <div className="space-y-3">
            <div className="flex items-start gap-2">
              <pre className="min-w-0 flex-1 rounded-md border bg-muted/40 p-3 font-mono text-xs break-all whitespace-pre-wrap select-all">{made}</pre>
              <Button type="button" size="icon" variant="outline" onClick={copy} aria-label={t("copied")}>
                <Copy />
              </Button>
            </div>
            <div className="text-sm">{t("usage")}</div>
            <pre className="rounded-md border bg-muted/40 p-3 font-mono text-xs break-all whitespace-pre-wrap select-all">{`Authorization: Bearer ${made}`}</pre>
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
            <CheckRow label={t("readOnly")} hint={t("readOnlyHint")} checked={readOnly} onChange={setReadOnly} />
            <Button type="submit" disabled={busy || !name.trim()}>
              <KeyRound /> {t("create")}
            </Button>
          </form>
        )}
      </CardContent>
    </Card>
  );
}
