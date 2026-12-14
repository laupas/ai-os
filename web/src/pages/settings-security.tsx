import { useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Copy, KeyRound, Loader2 } from "lucide-react";
import { useState, type ReactNode } from "react";
import { toast } from "sonner";
import { ErrorBox, Loading } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { settingsSecurityMessages } from "@/i18n/messages/settings-security";
import { api } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { useSecurity, type HandedKey, type SecurityStatus } from "@/lib/use-security";

/** The secrets key: where it comes from, which one it is (by fingerprint), what it
 * opens, and how to replace it. ai-os only reads the key from AIOS_SECRETS_KEY; a key
 * shown here is never stored, it takes effect once it is in the setting. */
export function SecurityPanel() {
  const { data, isLoading, error } = useSecurity();
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  return (
    <div className="max-w-3xl space-y-4">
      <KeyStatus status={data} />
      {data.origin === "data_dir" ? <MoveKey status={data} /> : null}
      <ReplaceKey status={data} />
    </div>
  );
}

function KeyStatus({ status }: { status: SecurityStatus }) {
  const t = useT(settingsSecurityMessages);
  const moving = status.previous_fingerprints.length > 0;
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("keyTitle")}</CardTitle>
        <CardDescription>{t("keyDescription")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-3 text-sm">
        <Row label={t("inUse")}>
          <code className="rounded bg-muted px-1.5 py-0.5 font-medium">{status.fingerprint}</code>{" "}
          {status.origin === "setting" ? (
            <Badge variant="secondary">{t("fromSetting")}</Badge>
          ) : (
            <Badge variant="destructive">{t("fromDataDir")}</Badge>
          )}
        </Row>
        {moving ? (
          <Row label={t("previous")}>
            {status.previous_fingerprints.map((f) => (
              <code key={f} className="mr-1 rounded bg-muted px-1.5 py-0.5">
                {f}
              </code>
            ))}
            <span className="text-muted-foreground">
              {status.on_previous ? t("stillOnPrevious", { count: status.on_previous }) : t("previousUnused")}
            </span>
          </Row>
        ) : null}
        <Row label={t("secrets")}>
          {status.unreadable.length === 0 ? (
            <span className="flex items-center gap-1.5">
              <CheckCircle2 className="size-4 text-success" /> {t("allOpened", { count: status.total })}
            </span>
          ) : (
            <span className="space-y-1">
              <span className="flex items-center gap-1.5 text-destructive">
                <AlertTriangle className="size-4" /> {t("unreadable", { count: status.unreadable.length, total: status.total })}
              </span>
              <span className="block text-muted-foreground">{status.unreadable.join(", ")}</span>
              <span className="block text-muted-foreground">{t("unreadableFix")}</span>
            </span>
          )}
        </Row>
      </CardContent>
    </Card>
  );
}

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="grid gap-1 sm:grid-cols-[6rem_minmax(0,1fr)] sm:gap-3">
      <span className="text-muted-foreground">{label}</span>
      <span className="min-w-0">{children}</span>
    </div>
  );
}

/** An older ai-os generated the key into the data dir: show it once, to put it into the setting. */
function MoveKey({ status }: { status: SecurityStatus }) {
  const [shown, setShown] = useState<HandedKey | null>(null);
  const confirm = useConfirm();
  const t = useT(settingsSecurityMessages);
  const reveal = async () => {
    if (!(await confirm({ title: t("confirmShowTitle"), body: t("confirmShowBody"), action: t("confirmShowAction") })))
      return;
    try {
      setShown(await api<HandedKey>("POST", "/api/security/data-dir-key"));
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  return (
    <Card className="border-warning/60">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <AlertTriangle className="size-4 text-warning" /> {t("moveTitle")}
        </CardTitle>
        <CardDescription>{t("moveDescription")}</CardDescription>
      </CardHeader>
      <CardContent>
        <Steps
          steps={[
            t("moveStep1"),
            t("moveStep2"),
            t("moveStep3", { fingerprint: status.fingerprint }),
          ]}
        />
        <Button className="mt-4" variant="outline" onClick={reveal}>
          <KeyRound /> {t("showKey")}
        </Button>
      </CardContent>
      <KeyDialog handed={shown} onClose={() => setShown(null)} title={t("dataDirKeyTitle")} />
    </Card>
  );
}

/** A new key, for a leak or as routine: handed out once, effective from the setting. */
function ReplaceKey({ status }: { status: SecurityStatus }) {
  const [handed, setHanded] = useState<HandedKey | null>(null);
  const [busy, setBusy] = useState(false);
  const confirm = useConfirm();
  const queryClient = useQueryClient();
  const t = useT(settingsSecurityMessages);
  const generate = async () => {
    if (!(await confirm({ title: t("confirmGenerateTitle"), body: t("confirmGenerateBody"), action: t("confirmGenerateAction") })))
      return;
    setBusy(true);
    try {
      setHanded(await api<HandedKey>("POST", "/api/security/keys"));
      void queryClient.invalidateQueries({ queryKey: ["security"] });
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("replaceTitle")}</CardTitle>
        <CardDescription>{t("replaceDescription")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 text-sm">
        <Steps
          steps={[
            t("replaceStep1"),
            t("replaceStep2", { fingerprint: status.fingerprint }),
            t("replaceStep3"),
            t("replaceStep4"),
          ]}
        />
        <p className="rounded-lg bg-muted p-3 text-muted-foreground">{t("afterLeak")}</p>
        <Button onClick={generate} disabled={busy}>
          {busy ? <Loader2 className="animate-spin" /> : <KeyRound />} {t("generate")}
        </Button>
      </CardContent>
      <KeyDialog handed={handed} onClose={() => setHanded(null)} title={t("newKeyTitle")} />
    </Card>
  );
}

function Steps({ steps }: { steps: string[] }) {
  return (
    <ol className="list-decimal space-y-1.5 pl-5 text-sm">
      {steps.map((step) => (
        <li key={step}>{step}</li>
      ))}
    </ol>
  );
}

/** Shows a key once; closed, it is gone from the page. */
function KeyDialog({ handed, onClose, title }: { handed: HandedKey | null; onClose: () => void; title: string }) {
  const t = useT(settingsSecurityMessages);
  const tc = useT(commonMessages);
  const copy = async () => {
    if (!handed) return;
    try {
      await navigator.clipboard.writeText(handed.key);
      toast.success(t("copiedToast"));
    } catch {
      toast.error(t("copyNotAllowed"));
    }
  };
  return (
    <Dialog open={handed !== null} onOpenChange={(open) => !open && onClose()}>
      <DialogContent className="sm:max-w-lg">
        <DialogTitle>{title}</DialogTitle>
        <DialogDescription>{t("shownOnce")}</DialogDescription>
        <code className="block rounded-lg border bg-muted p-3 font-mono text-sm break-all select-all">{handed?.key}</code>
        <div className="text-sm text-muted-foreground">
          {t.rich("fingerprint", { code: <code className="rounded bg-muted px-1.5 py-0.5 text-foreground">{handed?.fingerprint}</code> })}
        </div>
        <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
          <Button variant="outline" onClick={onClose}>
            {t("savedIt")}
          </Button>
          <Button onClick={copy}>
            <Copy /> {tc("copy")}
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
