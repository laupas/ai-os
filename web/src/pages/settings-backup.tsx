import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Download, History, Loader2, Upload } from "lucide-react";
import { useRef, useState, type ReactNode } from "react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { CheckRow } from "@/components/ui/checkbox";
import { locale, tr, useT } from "@/i18n/i18n";
import { settingsBackupMessages } from "@/i18n/messages/settings-backup";
import { api } from "@/lib/api";
import { useConfirm } from "@/lib/confirm";
import { href } from "@/lib/router";
import { useSecurity, type SecurityStatus } from "@/lib/use-security";

/** The three folders a backup can hold (README, "Where the data is"). */
const PARTS = ["config", "data", "storages"] as const;
type Part = (typeof PARTS)[number];

const PART_LABEL = { config: "partConfig", data: "partData", storages: "partStorages" } as const;
const PART_HINT = { config: "partConfigHint", data: "partDataHint", storages: "partStoragesHint" } as const;

interface BackupContents {
  created_at: string;
  aios_version: string;
  key_fingerprint: string;
  files: number;
  size: number;
  folders: Record<string, number>;
  /** Missing from a backup made before the choice existed: all three. */
  parts?: Part[];
}

interface RestoreStatus {
  pending: BackupContents | null;
  confirmed: boolean;
  failure: string | null;
  last: { restored_at: string; backup: BackupContents; kept_in: string } | null;
}

const stamp = (iso: string) => new Date(iso).toLocaleString(locale(), { dateStyle: "medium", timeStyle: "short" });

const sizeOf = (bytes: number) => (bytes > 1_000_000 ? `${(bytes / 1_000_000).toFixed(1)} MB` : `${Math.ceil(bytes / 1000)} kB`);

/** Download the data dir as one file, sealed with the secrets key, and restore one. */
export function BackupPanel() {
  return (
    <div className="max-w-3xl space-y-4">
      <DownloadCard />
      <RestoreCard />
    </div>
  );
}

function DownloadCard() {
  const { data: security } = useSecurity();
  const confirm = useConfirm();
  const t = useT(settingsBackupMessages);
  const [busy, setBusy] = useState(false);
  const [parts, setParts] = useState<Set<Part>>(() => new Set(PARTS));
  const toggle = (part: Part, on: boolean) =>
    setParts((now) => {
      const next = new Set(now);
      if (on) next.add(part);
      else next.delete(part);
      return next;
    });
  const download = async () => {
    if (!(await confirm({ title: t("confirmDownloadTitle"), body: t("confirmDownloadBody"), action: t("confirmDownloadAction") })))
      return;
    setBusy(true);
    try {
      // Not through api(): the answer is a file, not JSON.
      const response = await fetch("/api/backup", {
        method: "POST",
        headers: { "X-Aios": "1", "Content-Type": "application/json" },
        body: JSON.stringify({ parts: PARTS.filter((part) => parts.has(part)) }),
      });
      if (!response.ok) throw new Error((await response.text()) || response.statusText);
      const name = /filename="([^"]+)"/.exec(response.headers.get("Content-Disposition") ?? "")?.[1] ?? "aios-backup.aiosbackup";
      const blob = await response.blob();
      const link = document.createElement("a");
      link.href = URL.createObjectURL(blob);
      link.download = name;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
      toast.success(t("downloaded", { size: sizeOf(blob.size) }));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("downloadTitle")}</CardTitle>
        <CardDescription>{t("downloadDescription")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 text-sm">
        <div className="space-y-0.5">
          <div className="font-medium">{t("partsTitle")}</div>
          {PARTS.map((part) => (
            <CheckRow
              key={part}
              label={t(PART_LABEL[part])}
              hint={t(PART_HINT[part])}
              checked={parts.has(part)}
              onChange={(on) => toggle(part, on)}
            />
          ))}
          {parts.size === 0 ? <p className="text-muted-foreground">{t("partsNone")}</p> : null}
        </div>
        <div className="space-y-1.5">
          <div className="font-medium">{t("leftOut")}</div>
          <ul className="list-disc space-y-0.5 pl-5 text-muted-foreground">
            <li>{t("leftOutLogs")}</li>
            <li>{t("leftOutTranscripts")}</li>
            <li>{t("leftOutDecrypted")}</li>
          </ul>
        </div>
        <div className="space-y-1.5">
          <div className="font-medium">{t("encryptedTitle")}</div>
          <p className="text-muted-foreground">
            {t.rich("encryptedText", {
              fingerprint: security
                ? t.rich("fingerprintPart", { code: <code className="rounded bg-muted px-1.5 py-0.5 text-foreground">{security.fingerprint}</code> })
                : null,
              security: (
                <a className="underline" href={href("settings", "security")}>
                  {t("securityLink")}
                </a>
              ),
            })}
          </p>
        </div>
        <Button onClick={download} disabled={busy || parts.size === 0}>
          {busy ? <Loader2 className="animate-spin" /> : <Download />} {t("downloadButton")}
        </Button>
      </CardContent>
    </Card>
  );
}

/** Restarts for a restore, then reloads once ai-os answers. It answers "signed out"
 * then: signed-in browsers are not in a backup. */
async function restartForRestore() {
  await api("POST", "/api/restart");
  toast(tr(settingsBackupMessages)("restoring"));
  const wait = async () => {
    try {
      const response = await fetch("/api/me");
      if ([200, 401, 403].includes(response.status)) return location.reload();
    } catch {
      // not back yet
    }
    setTimeout(wait, 2000);
  };
  setTimeout(wait, 3000);
}

/** Upload a backup, see what it holds, then restore it at a restart. Nothing in the
 * data dir changes before the restart; the data a restore replaces is kept. */
function RestoreCard() {
  const { data: security } = useSecurity();
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const t = useT(settingsBackupMessages);
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const { data: status } = useQuery({
    queryKey: ["restore"],
    queryFn: () => api<RestoreStatus>("GET", "/api/backup/restore"),
  });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["restore"] });

  const upload = async (file: File) => {
    setBusy(true);
    try {
      // Not through api(): the body is the file itself.
      const response = await fetch("/api/backup/restore", {
        method: "POST",
        headers: { "X-Aios": "1", "Content-Type": "application/octet-stream" },
        body: file,
      });
      if (!response.ok) throw new Error((await response.text()) || response.statusText);
      toast.success(t("checked"));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
      void refresh();
    }
  };
  const discard = async () => {
    try {
      await api("DELETE", "/api/backup/restore");
      void refresh();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };
  const restore = async () => {
    if (
      !(await confirm({
        title: t("confirmRestoreTitle"),
        body: t("confirmRestoreBody"),
        action: t("restoreAndRestart"),
        destructive: true,
      }))
    )
      return;
    try {
      await api("POST", "/api/backup/restore/confirm");
      await restartForRestore();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>{t("restoreTitle")}</CardTitle>
        <CardDescription>{t.rich("restoreDescription", { folder: <code>.before-restore-</code> })}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4 text-sm">
        {status?.last ? (
          <Note icon={<History className="size-4 shrink-0 text-success" />}>
            {t.rich("restoredNote", {
              restored: stamp(status.last.restored_at),
              made: stamp(status.last.backup.created_at),
              folder: <code>{status.last.kept_in}</code>,
            })}
          </Note>
        ) : null}
        {status?.failure ? (
          <Note icon={<AlertTriangle className="size-4 shrink-0 text-destructive" />}>
            {t("failedNote", { error: status.failure })}
          </Note>
        ) : null}
        {status?.pending ? (
          <Pending contents={status.pending} security={security} />
        ) : (
          <>
            <input
              ref={input}
              type="file"
              accept=".aiosbackup"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) void upload(file);
              }}
            />
            <Button variant="outline" onClick={() => input.current?.click()} disabled={busy}>
              {busy ? <Loader2 className="animate-spin" /> : <Upload />} {t("chooseFile")}
            </Button>
          </>
        )}
        {status?.pending ? (
          <div className="flex flex-col-reverse gap-2 sm:flex-row">
            <Button variant="outline" onClick={discard}>
              {t("discard")}
            </Button>
            <Button variant="destructive" onClick={restore}>
              {status.confirmed ? t("restartToRestore") : t("restoreAndRestart")}
            </Button>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}

function Note({ icon, children }: { icon: ReactNode; children: ReactNode }) {
  return (
    <div className="flex gap-2 rounded-lg border bg-muted/40 p-3">
      {icon}
      <span>{children}</span>
    </div>
  );
}

function Pending({ contents, security }: { contents: BackupContents; security?: SecurityStatus }) {
  const t = useT(settingsBackupMessages);
  const known = security
    ? contents.key_fingerprint === security.fingerprint
      ? t("keyInUse")
      : t("previousKey")
    : null;
  const held = PARTS.filter((part) => (contents.parts ?? PARTS).includes(part));
  return (
    <div className="space-y-3 rounded-lg border p-3">
      <div className="flex items-center gap-2 font-medium">
        <CheckCircle2 className="size-4 text-success" /> {t("checkedReady")}
      </div>
      <dl className="grid gap-x-4 gap-y-1 sm:grid-cols-[8rem_minmax(0,1fr)]">
        <dt className="text-muted-foreground">{t("made")}</dt>
        <dd>{t("madeValue", { date: stamp(contents.created_at), version: contents.aios_version })}</dd>
        <dt className="text-muted-foreground">{t("key")}</dt>
        <dd>
          <code className="rounded bg-muted px-1.5 py-0.5">{contents.key_fingerprint}</code>
          {known ? <span className="ml-2 text-muted-foreground">{known}</span> : null}
        </dd>
        <dt className="text-muted-foreground">{t("holds")}</dt>
        <dd>{t("holdsValue", { count: contents.files, size: sizeOf(contents.size) })}</dd>
        <dt className="text-muted-foreground">{t("replaces")}</dt>
        <dd>
          {held.map((part) => t(PART_LABEL[part])).join(", ")}
          {held.length < PARTS.length ? <span className="block text-muted-foreground">{t("othersStay")}</span> : null}
        </dd>
      </dl>
      <div className="flex flex-wrap gap-1.5">
        {Object.entries(contents.folders).map(([name, count]) => (
          <Badge key={name} variant="secondary" className="font-normal">
            {name} · {count}
          </Badge>
        ))}
      </div>
    </div>
  );
}
