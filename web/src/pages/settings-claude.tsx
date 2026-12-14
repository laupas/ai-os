import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, KeyRound, Loader2, PlugZap, Power, Save, Ticket, XCircle } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { ErrorBox, Loading } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Hint, Input, Label } from "@/components/ui/input";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { settingsClaudeMessages } from "@/i18n/messages/settings-claude";
import { api, type ClaudeAuth, type ClaudeSettings, type SignInCheck } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { restartAiOs } from "@/lib/restart";
import { cn } from "@/lib/utils";

type ClaudeKey = keyof (typeof settingsClaudeMessages)["en"];

// The texts are message keys, translated at render.
const CHOICES: { auth: ClaudeAuth; title: ClaudeKey; body: ClaudeKey; icon: typeof KeyRound; field: ClaudeKey; placeholder: string; hint: ClaudeKey; pasteFirst: ClaudeKey }[] = [
  {
    auth: "subscription",
    title: "subscriptionTitle",
    body: "subscriptionBody",
    icon: Ticket,
    field: "subscriptionField",
    placeholder: "sk-ant-oat01-…",
    hint: "subscriptionHint",
    pasteFirst: "pasteFirstSubscription",
  },
  {
    auth: "api_key",
    title: "apiKeyTitle",
    body: "apiKeyBody",
    icon: KeyRound,
    field: "apiKeyField",
    placeholder: "sk-ant-api03-…",
    hint: "apiKeyHint",
    pasteFirst: "pasteFirstApiKey",
  },
];

function SourceBadge({ source }: { source: "variable" | "environment" | null }) {
  const t = useT(settingsClaudeMessages);
  if (source === "variable") return <Badge variant="success">{t("sourceSet")}</Badge>;
  if (source === "environment") return <Badge variant="warning">{t("sourceEnvironment")}</Badge>;
  return <Badge variant="destructive">{t("sourceNotSet")}</Badge>;
}

export function ClaudePanel() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["settings-claude"],
    queryFn: () => api<ClaudeSettings>("GET", "/api/settings/claude"),
  });
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  return <ClaudeForm key={data.auth} data={data} />;
}

function ClaudeForm({ data }: { data: ClaudeSettings }) {
  const [auth, setAuth] = useState<ClaudeAuth>(data.auth);
  const [value, setValue] = useState("");
  const [saving, setSaving] = useState(false);
  const [checking, setChecking] = useState(false);
  const [checked, setChecked] = useState<SignInCheck | null>(null);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const t = useT(settingsClaudeMessages);
  const tc = useT(commonMessages);
  const choice = CHOICES.find((c) => c.auth === auth)!;
  const credential = data.credentials[auth];
  const changed = auth !== data.auth || value.trim() !== "";
  const needsValue = auth !== data.auth && credential.source === null && value.trim() === "";
  const nothingToCheck = credential.source === null && value.trim() === "";

  const check = async () => {
    setChecking(true);
    setChecked(null);
    try {
      setChecked(await api<SignInCheck>("POST", "/api/settings/claude/check", { auth, value: value.trim() || null }));
    } catch (e) {
      setChecked({ ok: false, error: (e as Error).message, model: null, seconds: 0 });
    } finally {
      setChecking(false);
    }
  };

  const save = async () => {
    setSaving(true);
    try {
      const state = await api<ClaudeSettings>("PUT", "/api/settings/claude", { auth, value: value.trim() || null });
      queryClient.setQueryData(["settings-claude"], state);
      void queryClient.invalidateQueries({ queryKey: ["settings"] });
      void queryClient.invalidateQueries({ queryKey: ["restart-needed"] });
      void queryClient.invalidateQueries({ queryKey: ["health"] });
      setValue("");
      toast.success(state.auth !== state.running_auth ? t("savedRestart") : t("savedNextTurn"));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setSaving(false);
    }
  };
  const restart = async () => {
    if (!(await confirm({ title: t("restartTitle"), body: t("restartBody"), action: t("restartAction") })))
      return;
    try {
      await restartAiOs();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  return (
    <Card className="max-w-3xl">
      <CardHeader>
        <CardTitle>Claude</CardTitle>
        <CardDescription>{t("description")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-5">
        <div role="radiogroup" className="grid gap-3 sm:grid-cols-2">
          {CHOICES.map((c) => {
            const selected = c.auth === auth;
            return (
              <button
                key={c.auth}
                type="button"
                role="radio"
                aria-checked={selected}
                onClick={() => {
                  setAuth(c.auth);
                  setChecked(null);
                }}
                className={cn(
                  "flex flex-col gap-2 rounded-lg border p-4 text-left transition-colors hover:bg-muted/50",
                  selected && "border-primary ring-2 ring-primary/30",
                )}
              >
                <span className="flex items-center gap-2 font-medium">
                  <c.icon className="size-4" /> {t(c.title)}
                  {c.auth === data.running_auth ? <Badge variant="secondary">{t("inUse")}</Badge> : null}
                </span>
                <span className="text-sm text-muted-foreground">{t(c.body)}</span>
                <span className="flex items-center gap-2 text-xs text-muted-foreground">
                  <code>{data.credentials[c.auth].variable}</code> <SourceBadge source={data.credentials[c.auth].source} />
                </span>
              </button>
            );
          })}
        </div>

        <Label>
          {t(choice.field)}
          <Input
            type="password"
            autoComplete="off"
            spellCheck={false}
            className="font-mono"
            placeholder={credential.source === "variable" ? t("placeholderSet") : choice.placeholder}
            value={value}
            onChange={(e) => {
              setValue(e.target.value);
              setChecked(null);
            }}
          />
          <Hint>
            {t(choice.hint)}
            {credential.source === "environment" ? ` ${t("fromEnvironment")}` : null}
          </Hint>
        </Label>

        <div className="flex flex-wrap items-center gap-3">
          <Button onClick={save} disabled={!changed || needsValue || saving}>
            <Save /> {tc("save")}
          </Button>
          <Button
            variant="outline"
            onClick={check}
            disabled={nothingToCheck || checking}
            title={value.trim() ? t("tryPasted") : t("tryStored")}
          >
            {checking ? <Loader2 className="animate-spin" /> : <PlugZap />} {t("test")}
          </Button>
          {needsValue ? <Hint>{t(choice.pasteFirst)}</Hint> : null}
          {data.auth !== data.running_auth ? (
            <>
              <span className="text-sm">{t("savedAs", { choice: t(CHOICES.find((c) => c.auth === data.auth)!.title) })}</span>
              <Button variant="outline" onClick={restart}>
                <Power /> {t("restartNow")}
              </Button>
            </>
          ) : null}
        </div>
        {checked ? (
          <div
            role="status"
            className={cn(
              "flex items-start gap-2 rounded-lg p-3 text-sm",
              checked.ok ? "bg-success/15 text-success" : "bg-destructive/15 text-destructive",
            )}
          >
            {checked.ok ? <CheckCircle2 className="mt-0.5 size-4 shrink-0" /> : <XCircle className="mt-0.5 size-4 shrink-0" />}
            <span>
              {checked.ok
                ? checked.model
                  ? t("worksModel", { model: checked.model, seconds: checked.seconds })
                  : t("works", { seconds: checked.seconds })
                : t("doesNotWork", { error: checked.error })}
              {checked.ok && value.trim() ? ` ${t("notSavedYet")}` : null}
            </span>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
