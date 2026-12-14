import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Loader2, Pencil, Plus, Send, Trash2, TriangleAlert, XCircle } from "lucide-react";
import { RenameButton } from "@/components/rename-button";
import { useState } from "react";
import { toast } from "sonner";
import { ErrorBox, Loading } from "@/components/page";
import { HistoryButton } from "@/components/history-button";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Hint, Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Switch } from "@/components/ui/switch";
import { api, type WebhookDestination } from "@/lib/api";
import { tr, useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { settingsWebhooksMessages } from "@/i18n/messages/settings-webhooks";
import { useConfirm } from "@/lib/confirm";
import { href } from "@/lib/router";
import { cn } from "@/lib/utils";

type Listing = { enabled: boolean; destinations: WebhookDestination[] };
type BodyFormat = "json" | "text" | "none";

const DEFAULT_FIELDS = {
  type: "object",
  properties: { text: { type: "string", description: "The message" } },
  required: ["text"],
};

/** The webhook channel's destinations, inside its card in Settings → Channels.
 * Unlike the channel's switch, a destination applies at once. */
export function WebhookDestinations() {
  const t = useT(settingsWebhooksMessages);
  const c = useT(commonMessages);
  const { data, isLoading, error } = useQuery({
    queryKey: ["webhooks"],
    queryFn: () => api<Listing>("GET", "/api/webhooks"),
  });
  const [editing, setEditing] = useState<WebhookDestination | "new" | null>(null);
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  return (
    <div className="space-y-2 border-t pt-4">
      <div className="flex items-center gap-2">
        <span className="flex-1 text-sm font-medium">{t("destinations")}</span>
        <Button size="sm" variant="outline" onClick={() => setEditing("new")}>
          <Plus /> {t("newDestination")}
        </Button>
      </div>
      {data.destinations.length ? (
        data.destinations.map((d) => (
          <div key={d.name} className={cn("flex items-start gap-3 rounded-lg border p-3", !d.enabled && "opacity-70")}>
            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium">{d.name}</span>
                <Badge variant="outline">{d.method}</Badge>
                <Badge variant={d.approval === "allow" ? "warning" : d.approval === "deny" ? "destructive" : "secondary"}>
                  {d.approval === "ask" ? t("asksFirst") : d.approval === "allow" ? t("noApproval") : t("agentsRefused")}
                </Badge>
                {d.enabled ? null : <Badge variant="secondary">{t("off")}</Badge>}
              </div>
              {d.description ? <p className="text-sm text-muted-foreground">{d.description}</p> : null}
              <p className="truncate font-mono text-xs text-muted-foreground">{d.url}</p>
              {d.missing.length ? (
                <p className="flex items-center gap-1 text-xs text-destructive">
                  <TriangleAlert className="size-3" /> {t("notSet")}{" "}
                  <a className="underline" href={href("variables")}>
                    {d.missing.join(", ")}
                  </a>
                </p>
              ) : null}
            </div>
            <Button size="sm" variant="outline" onClick={() => setEditing(d)}>
              <Pencil /> {c("edit")}
            </Button>
          </div>
        ))
      ) : (
        <p className="text-sm text-muted-foreground">{t("noDestinations")}</p>
      )}
      <Sheet open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <SheetContent side="right" className="gap-0 p-0 sm:max-w-2xl">
          {editing !== null ? <DestinationForm destination={editing === "new" ? null : editing} onDone={() => setEditing(null)} /> : null}
        </SheetContent>
      </Sheet>
    </div>
  );
}

function bodyFormat(body: unknown): BodyFormat {
  if (body === null || body === undefined || body === "") return "none";
  return typeof body === "string" ? "text" : "json";
}

function sampleFields(schemaText: string): string {
  try {
    const properties = JSON.parse(schemaText).properties ?? {};
    const sample = Object.fromEntries(
      Object.entries(properties as Record<string, { type?: string }>).map(([k, p]) => [
        k,
        p.type === "number" || p.type === "integer" ? 0 : p.type === "boolean" ? false : tr(settingsWebhooksMessages)("sampleValue"),
      ]),
    );
    return JSON.stringify(sample, null, 2);
  } catch {
    return "{}";
  }
}

function DestinationForm({ destination: d, onDone }: { destination: WebhookDestination | null; onDone: () => void }) {
  const t = useT(settingsWebhooksMessages);
  const c = useT(commonMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const [name, setName] = useState("");
  const [description, setDescription] = useState(d?.description ?? "");
  const [method, setMethod] = useState<WebhookDestination["method"]>(d?.method ?? "POST");
  const [url, setUrl] = useState(d?.url ?? "");
  const [headers, setHeaders] = useState<[string, string][]>(Object.entries(d?.headers ?? {}));
  const [fields, setFields] = useState(JSON.stringify(d?.fields ?? DEFAULT_FIELDS, null, 2));
  const [format, setFormat] = useState<BodyFormat>(d ? bodyFormat(d.body) : "json");
  const [body, setBody] = useState(
    d ? (typeof d.body === "string" ? d.body : d.body == null ? "" : JSON.stringify(d.body, null, 2)) : '{\n  "text": "{{text}}"\n}',
  );
  const [approval, setApproval] = useState<WebhookDestination["approval"]>(d?.approval ?? "ask");
  const [enabled, setEnabled] = useState(d?.enabled ?? true);
  const [sample, setSample] = useState(() => sampleFields(fields));
  const [busy, setBusy] = useState<"save" | "test" | null>(null);
  const [tested, setTested] = useState<{ ok: boolean; detail: string } | null>(null);

  /** The destination as typed, or a message saying which part is not JSON. */
  const typed = (): Record<string, unknown> | string => {
    let parsedFields: unknown;
    try {
      parsedFields = JSON.parse(fields);
    } catch {
      return t("fieldsNotJson");
    }
    let parsedBody: unknown = null;
    if (format === "json") {
      try {
        parsedBody = JSON.parse(body);
      } catch {
        return t("bodyNotJson");
      }
    } else if (format === "text") parsedBody = body;
    return {
      description: description.trim(),
      method,
      url: url.trim(),
      headers: Object.fromEntries(headers.filter(([k]) => k.trim()).map(([k, v]) => [k.trim(), v])),
      fields: parsedFields,
      body: method === "GET" ? null : parsedBody,
      approval,
      enabled,
    };
  };

  const save = async () => {
    const value = typed();
    if (typeof value === "string") return toast.error(value);
    setBusy("save");
    try {
      if (d) await api("PUT", `/api/webhooks/${encodeURIComponent(d.name)}`, value);
      else await api("POST", "/api/webhooks", { ...value, name: name.trim() });
      toast.success(t("savedNextTurn"));
      void queryClient.invalidateQueries({ queryKey: ["webhooks"] });
      onDone();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(null);
    }
  };

  const test = async () => {
    const value = typed();
    if (typeof value === "string") return setTested({ ok: false, detail: value });
    let sampleFieldsValue: unknown;
    try {
      sampleFieldsValue = JSON.parse(sample);
    } catch {
      return setTested({ ok: false, detail: t("sampleNotJson") });
    }
    setBusy("test");
    setTested(null);
    try {
      setTested(
        await api<{ ok: boolean; detail: string }>("POST", "/api/webhooks/test", {
          destination: { ...value, name: d?.name ?? (name.trim() || "test") },
          fields: sampleFieldsValue,
        }),
      );
    } catch (e) {
      setTested({ ok: false, detail: (e as Error).message });
    } finally {
      setBusy(null);
    }
  };

  const remove = async () => {
    if (!d) return;
    const ok = await confirm({ title: t("deleteTitle", { name: d.name }), body: t("deleteBody"), action: c("delete"), destructive: true });
    if (!ok) return;
    try {
      await api("DELETE", `/api/webhooks/${encodeURIComponent(d.name)}`);
      void queryClient.invalidateQueries({ queryKey: ["webhooks"] });
      onDone();
    } catch (e) {
      toast.error((e as Error).message);
    }
  };

  return (
    <form
      className="flex h-full flex-col"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      <SheetHeader className="border-b">
        <SheetTitle className="flex items-center gap-2">
          {d ? d.name : t("newDestination")}
          {d ? <RenameButton kind="webhook" name={d.name} size="icon" onRenamed={() => onDone()} /> : null}
        </SheetTitle>
        <SheetDescription>
          {t("sheetDescription")}
        </SheetDescription>
      </SheetHeader>
      <div className="flex flex-1 flex-col gap-4 overflow-y-auto p-4">
        {d ? null : (
          <Label>
            {c("name")}
            <Input required pattern="[a-z][a-z0-9\-]*" value={name} onChange={(e) => setName(e.target.value)} placeholder="n8n-alerts" />
            <Hint>{t("nameHint")}</Hint>
          </Label>
        )}
        <Label>
          {t("whatFor")}
          <Textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} placeholder={t("whatForPlaceholder")} />
          <Hint>{t("whatForHint")}</Hint>
        </Label>
        <div className="flex gap-2">
          <Label className="w-28 shrink-0">
            {t("method")}
            <NativeSelect value={method} onChange={(e) => setMethod(e.target.value as WebhookDestination["method"])}>
              {["POST", "PUT", "PATCH", "GET"].map((m) => (
                <option key={m}>{m}</option>
              ))}
            </NativeSelect>
          </Label>
          <Label className="flex-1">
            URL
            <Input required className="font-mono text-xs" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://n8n.example.com/webhook/${N8N_HOOK_ID}" />
          </Label>
        </div>
        <Hint className="-mt-2">{t("urlHint")}</Hint>
        <div className="space-y-1.5">
          <div className="text-sm font-medium">{t("headers")}</div>
          {headers.map(([k, v], i) => (
            <div key={i} className="flex gap-2">
              <Input
                className="w-48 font-mono text-xs"
                value={k}
                placeholder="Authorization"
                onChange={(e) => setHeaders((all) => all.map((h, j) => (j === i ? [e.target.value, h[1]] : h)))}
              />
              <Input
                className="flex-1 font-mono text-xs"
                value={v}
                placeholder="Bearer ${HOOK_TOKEN}"
                onChange={(e) => setHeaders((all) => all.map((h, j) => (j === i ? [h[0], e.target.value] : h)))}
              />
              <Button type="button" size="icon" variant="ghost" aria-label={t("removeHeader")} onClick={() => setHeaders((all) => all.filter((_, j) => j !== i))}>
                <Trash2 />
              </Button>
            </div>
          ))}
          <Button type="button" size="sm" variant="outline" onClick={() => setHeaders((all) => [...all, ["", ""]])}>
            <Plus /> {t("header")}
          </Button>
          <Hint className="block">{t("headersHint")}</Hint>
        </div>
        <Label>
          {t("fields")}
          <Textarea
            spellCheck={false}
            rows={8}
            className="font-mono text-xs md:text-xs"
            value={fields}
            onChange={(e) => setFields(e.target.value)}
            onBlur={() => setSample((s) => (s.trim() === "{}" || !s.trim() ? sampleFields(fields) : s))}
          />
          <Hint>{t("fieldsHint")}</Hint>
        </Label>
        {method === "GET" ? null : (
          <div className="space-y-1.5">
            <div className="flex items-center gap-2">
              <span className="flex-1 text-sm font-medium">{t("body")}</span>
              <NativeSelect className="w-28" value={format} onChange={(e) => setFormat(e.target.value as BodyFormat)} aria-label={t("bodyFormat")}>
                <option value="json">JSON</option>
                <option value="text">{t("text")}</option>
                <option value="none">{c("none")}</option>
              </NativeSelect>
            </div>
            {format === "none" ? null : (
              <Textarea spellCheck={false} rows={8} className="font-mono text-xs md:text-xs" value={body} onChange={(e) => setBody(e.target.value)} />
            )}
            <Hint className="block">
              {format === "json"
                ? t("bodyJsonHint")
                : format === "text"
                  ? t("bodyTextHint")
                  : t("noBody")}
            </Hint>
          </div>
        )}
        <div className="flex flex-wrap items-end gap-4">
          <Label className="w-56">
            {t("approval")}
            <NativeSelect value={approval} onChange={(e) => setApproval(e.target.value as WebhookDestination["approval"])}>
              <option value="ask">{t("approvalAsk")}</option>
              <option value="allow">{t("approvalAllow")}</option>
              <option value="deny">{t("approvalDeny")}</option>
            </NativeSelect>
          </Label>
          <label className="flex h-9 items-center gap-2 text-sm">
            <Switch checked={enabled} onCheckedChange={setEnabled} aria-label={t("destinationOn")} /> {enabled ? c("on") : c("off")}
          </label>
        </div>
        <div className="space-y-2 rounded-lg border bg-muted/30 p-3">
          <Label>
            {t("testWith")}
            <Textarea spellCheck={false} rows={4} className="font-mono text-xs md:text-xs" value={sample} onChange={(e) => setSample(e.target.value)} />
            <Hint>{t("testHint")}</Hint>
          </Label>
          <Button type="button" size="sm" variant="outline" onClick={test} disabled={busy !== null}>
            {busy === "test" ? <Loader2 className="animate-spin" /> : <Send />} {t("sendTest")}
          </Button>
          {tested ? (
            <div
              role="status"
              className={cn("flex items-start gap-2 rounded-lg p-3 text-sm", tested.ok ? "bg-success/15 text-success" : "bg-destructive/15 text-destructive")}
            >
              {tested.ok ? <CheckCircle2 className="mt-0.5 size-4 shrink-0" /> : <XCircle className="mt-0.5 size-4 shrink-0" />}
              <span className="break-all">{tested.detail}</span>
            </div>
          ) : null}
        </div>
      </div>
      <div className="flex gap-2 border-t p-4 pb-[calc(env(safe-area-inset-bottom)+1rem)]">
        <Button type="submit" disabled={busy !== null} className="flex-1 sm:flex-none">
          {busy === "save" ? <Loader2 className="animate-spin" /> : null}
          {d ? c("save") : c("create")}
        </Button>
        <Button type="button" variant="outline" onClick={onDone}>
          {c("cancel")}
        </Button>
        {d ? <HistoryButton kind="webhooks" id={d.name} onRestored={onDone} /> : null}
        <span className="flex-1" />
        {d ? (
          <Button type="button" variant="ghost" className="text-destructive" onClick={remove}>
            {c("delete")}
          </Button>
        ) : null}
      </div>
    </form>
  );
}
