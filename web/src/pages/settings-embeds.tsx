import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Copy, Loader2, MessageSquare, Pencil, Plus, TriangleAlert } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { AudiencePicker } from "@/components/audience-picker";
import { HistoryButton } from "@/components/history-button";
import { ErrorBox, Loading } from "@/components/page";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CheckRow } from "@/components/ui/checkbox";
import { Hint, Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Switch } from "@/components/ui/switch";
import { api, type AudienceGroup, type EmbedAppearanceSettings, type EmbeddedChat } from "@/lib/api";
import { tr, useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { settingsEmbedsMessages } from "@/i18n/messages/settings-embeds";
import { THEMES } from "@/lib/theme";
import { useConfirm } from "@/lib/confirm";
import { cn } from "@/lib/utils";

type Listing = {
  own_login: boolean;
  agents: string[];
  /** Knowledge collections, with the agents granted each. */
  knowledge: { name: string; agents: string[]; enabled: boolean }[];
  groups: AudienceGroup[];
  users: { id: string; name: string }[];
  embeds: EmbeddedChat[];
};

const DEFAULT_LOOK: EmbedAppearanceSettings = {
  mode: "system",
  accent: "indigo",
  show_header: true,
  placeholder: "",
  button_label: "Chat",
  button_color: "#4f46e5",
  button_position: "right",
  panel_width: 400,
  panel_height: 640,
};

const DEFAULT_FIELDS = {
  type: "object",
  properties: {
    page_url: { type: "string", maxLength: 500, description: "The address of the page the chat is on" },
    page_title: { type: "string", maxLength: 200, description: "The title of the page the chat is on" },
  },
};

/** The page values the script sends by itself; the others are set by the page. */
const AUTOMATIC = ["page_url", "page_title"];

function fieldNames(e: EmbeddedChat): string[] {
  return Object.keys(e.metadata.fields.properties ?? {});
}

/** The frame to put into another site's page, with the page's values as `ctx_<name>`. */
function frameSnippet(e: EmbeddedChat): string {
  const names = fieldNames(e);
  const query = names.length ? `?${names.map((n) => `ctx_${n}=…`).join("&")}` : "";
  const allow = e.allow_voice ? ` allow="microphone ${location.origin}"` : "";
  return `<iframe src="${location.origin}${e.path}${query}" title="${e.title.replace(/"/g, "&quot;")}"${allow} style="width:100%;height:640px;border:0"></iframe>`;
}

/** The script that puts a chat button on the page (or the chat into `data-target`),
 * and sends the page's address and title by itself. */
function scriptSnippet(e: EmbeddedChat): string {
  const ctx = fieldNames(e)
    .filter((n) => !AUTOMATIC.includes(n))
    .map((n) => ` data-ctx-${n.replace(/_/g, "-")}="…"`)
    .join("");
  return `<script src="${location.origin}/static/embed.js" data-embed="${e.name}"${ctx} async></script>`;
}

/** The script as a whole, inline, for pages that may not load a script from another
 * site: the same loader, told where ai-os is with data-origin. */
async function inlineSnippet(e: EmbeddedChat): Promise<string> {
  const response = await fetch("/static/embed.js", { cache: "no-cache" });
  if (!response.ok) throw new Error(tr(settingsEmbedsMessages)("readEmbedFailed", { status: String(response.status) }));
  const code = (await response.text()).replace(/^\/\*[\s\S]*?\*\/\s*/, "");
  const attributes = scriptSnippet(e)
    .replace(/^<script src="[^"]*"/, "")
    .replace(/ async><\/script>$/, "");
  return `<script data-origin="${location.origin}"${attributes}>\n${code}</script>`;
}

async function copyInline(e: EmbeddedChat) {
  try {
    await copyText(await inlineSnippet(e), "copiedInline");
  } catch (error) {
    toast.error((error as Error).message);
  }
}

async function copyText(text: string, done: "copiedFrame" | "copiedScript" | "copiedInline") {
  const t = tr(settingsEmbedsMessages);
  try {
    await navigator.clipboard.writeText(text);
    toast.success(t(done));
  } catch {
    toast.error(t("copyFailed"));
  }
}

/** The embedded chats, inside the embed channel's card in Settings → Channels. Unlike
 * the channel's switch, a change applies at once. */
export function EmbeddedChats() {
  const t = useT(settingsEmbedsMessages);
  const c = useT(commonMessages);
  const { data, isLoading, error } = useQuery({ queryKey: ["embeds"], queryFn: () => api<Listing>("GET", "/api/embeds") });
  const [editing, setEditing] = useState<EmbeddedChat | "new" | null>(null);
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  return (
    <div className="space-y-2 border-t pt-4">
      <div className="flex items-center gap-2">
        <span className="flex-1 text-sm font-medium">{t("embeddedChats")}</span>
        <Button size="sm" variant="outline" onClick={() => setEditing("new")}>
          <Plus /> {t("newEmbeddedChat")}
        </Button>
      </div>
      {data.own_login ? null : (
        <p className="flex items-center gap-1 text-xs text-destructive">
          <TriangleAlert className="size-3" /> {t("needsOwnLogin")}
        </p>
      )}
      {data.embeds.length ? (
        data.embeds.map((e) => (
          <div key={e.name} className={cn("flex items-start gap-3 rounded-lg border p-3", !e.enabled && "opacity-70")}>
            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-medium">{e.title}</span>
                <Badge variant="outline">{e.agent}</Badge>
                {e.access === "anonymous" ? <Badge variant="warning">{t("anonymous")}</Badge> : null}
                {e.enabled ? null : <Badge variant="secondary">{t("off")}</Badge>}
              </div>
              {e.description ? <p className="text-sm text-muted-foreground">{e.description}</p> : null}
              <p className="truncate font-mono text-xs text-muted-foreground">
                {t("onOrigins", { path: e.path, origins: e.allowed_origins.join(", ") })}
              </p>
            </div>
            <Button size="sm" variant="ghost" onClick={() => copyText(frameSnippet(e), "copiedFrame")} title={t("copyFrameTitle")}>
              <Copy /> iframe
            </Button>
            <Button size="sm" variant="ghost" onClick={() => copyText(scriptSnippet(e), "copiedScript")} title={t("copyScriptTitle")}>
              <Copy /> {t("script")}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => copyInline(e)} title={t("copyInlineTitle")}>
              <Copy /> {t("inline")}
            </Button>
            <Button size="sm" variant="outline" onClick={() => setEditing(e)}>
              <Pencil /> {c("edit")}
            </Button>
          </div>
        ))
      ) : (
        <p className="text-sm text-muted-foreground">{t("noEmbeds")}</p>
      )}
      <Sheet open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <SheetContent side="right" className="gap-0 p-0 sm:max-w-2xl">
          {editing !== null ? <EmbedForm embed={editing === "new" ? null : editing} listing={data} onDone={() => setEditing(null)} /> : null}
        </SheetContent>
      </Sheet>
    </div>
  );
}

function EmbedForm({ embed: e, listing, onDone }: { embed: EmbeddedChat | null; listing: Listing; onDone: () => void }) {
  const t = useT(settingsEmbedsMessages);
  const c = useT(commonMessages);
  const queryClient = useQueryClient();
  const confirm = useConfirm();
  const [name, setName] = useState("");
  const [title, setTitle] = useState(e?.title ?? "");
  const [description, setDescription] = useState(e?.description ?? "");
  const [agent, setAgent] = useState(e?.agent ?? listing.agents[0] ?? "");
  const [available, setAvailable] = useState<string[] | null>(e?.available_to ?? null);
  const [origins, setOrigins] = useState((e?.allowed_origins ?? []).join("\n"));
  const [greeting, setGreeting] = useState(e?.greeting ?? "");
  const [hours, setHours] = useState(String(e?.session_hours ?? 8));
  const [statics, setStatics] = useState<[string, string][]>(Object.entries(e?.metadata.static ?? {}));
  const [fields, setFields] = useState(JSON.stringify(e?.metadata.fields ?? DEFAULT_FIELDS, null, 2));
  const [enabled, setEnabled] = useState(e?.enabled ?? true);
  const [allowImages, setAllowImages] = useState(e?.allow_images ?? false);
  const [knowledge, setKnowledge] = useState<string[]>(e?.knowledge ?? []);
  const [allowVoice, setAllowVoice] = useState(e?.allow_voice ?? false);
  const [access, setAccess] = useState<EmbeddedChat["access"]>(e?.access ?? "signed_in");
  const [guest, setGuest] = useState(e?.guest_user ?? "");
  const [look, setLook] = useState<EmbedAppearanceSettings>({ ...DEFAULT_LOOK, ...e?.appearance });
  const setLookValue = <K extends keyof EmbedAppearanceSettings>(key: K, value: EmbedAppearanceSettings[K]) =>
    setLook((current) => ({ ...current, [key]: value }));
  const [busy, setBusy] = useState(false);
  const granted = listing.knowledge.filter((k) => k.agents.includes(agent));

  const save = async () => {
    let parsedFields: unknown;
    try {
      parsedFields = JSON.parse(fields);
    } catch {
      return toast.error(t("pageValuesNotJson"));
    }
    const value = {
      title: title.trim(),
      description: description.trim(),
      agent,
      available_to: available,
      allowed_origins: origins
        .split(/[\s,]+/)
        .map((o) => o.trim())
        .filter(Boolean),
      greeting: greeting.trim(),
      session_hours: Number(hours) || 8,
      metadata: {
        static: Object.fromEntries(statics.filter(([k]) => k.trim()).map(([k, v]) => [k.trim(), v])),
        fields: parsedFields,
      },
      access,
      guest_user: access === "anonymous" ? guest || null : null,
      appearance: look,
      allow_images: allowImages,
      knowledge: knowledge.filter((k) => granted.some((g) => g.name === k)),
      allow_voice: allowVoice,
      enabled,
    };
    setBusy(true);
    try {
      if (e) await api("PUT", `/api/embeds/${encodeURIComponent(e.name)}`, value);
      else await api("POST", "/api/embeds", { ...value, name: name.trim() });
      toast.success(t("savedAtOnce"));
      void queryClient.invalidateQueries({ queryKey: ["embeds"] });
      onDone();
    } catch (error) {
      toast.error((error as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const remove = async () => {
    if (!e) return;
    const ok = await confirm({
      title: t("deleteTitle", { title: e.title }),
      body: t("deleteBody"),
      action: c("delete"),
      destructive: true,
    });
    if (!ok) return;
    try {
      await api("DELETE", `/api/embeds/${encodeURIComponent(e.name)}`);
      void queryClient.invalidateQueries({ queryKey: ["embeds"] });
      onDone();
    } catch (error) {
      toast.error((error as Error).message);
    }
  };

  return (
    <form
      className="flex h-full flex-col"
      onSubmit={(event) => {
        event.preventDefault();
        void save();
      }}
    >
      <SheetHeader className="border-b">
        <SheetTitle>{e ? e.title : t("newEmbeddedChat")}</SheetTitle>
        <SheetDescription>{t("sheetDescription")}</SheetDescription>
      </SheetHeader>
      <div className="flex flex-1 flex-col gap-4 overflow-y-auto p-4">
        {e ? null : (
          <Label>
            {c("name")}
            <Input required pattern="[a-z][a-z0-9\-]*" value={name} onChange={(ev) => setName(ev.target.value)} placeholder="qms-helpdesk" />
            <Hint>{t("nameHint")}</Hint>
          </Label>
        )}
        <Label>
          {t("title")}
          <Input required value={title} onChange={(ev) => setTitle(ev.target.value)} placeholder="QMS Helpdesk" />
        </Label>
        <Label>
          {c("description")}
          <Textarea rows={2} value={description} onChange={(ev) => setDescription(ev.target.value)} placeholder={t("descriptionPlaceholder")} />
        </Label>
        <Label>
          {t("agent")}
          <NativeSelect value={agent} onChange={(ev) => setAgent(ev.target.value)}>
            {listing.agents.map((a) => (
              <option key={a}>{a}</option>
            ))}
          </NativeSelect>
          <Hint>{t("agentHint")}</Hint>
        </Label>
        <div className="space-y-1">
          <div className="text-sm font-medium">{t("knowledge")}</div>
          {granted.length ? (
            granted.map((k) => (
              <CheckRow
                key={k.name}
                label={
                  <span>
                    {k.name}
                  </span>
                }
                checked={knowledge.includes(k.name)}
                onChange={(on) => setKnowledge((all) => (on ? [...all, k.name] : all.filter((n) => n !== k.name)))}
              />
            ))
          ) : (
            <p className="text-sm text-muted-foreground">{t("noKnowledge")}</p>
          )}
          <Hint className="block">{t("knowledgeHint")}</Hint>
        </div>
        <Label>
          {t("access")}
          <NativeSelect
            value={access}
            onChange={(ev) => {
              const next = ev.target.value as EmbeddedChat["access"];
              setAccess(next);
              // An anonymous embed's guest user is never an administrator, so
              // "administrators only" (null) cannot work: default it to everyone.
              if (next === "anonymous" && available === null) setAvailable(["everyone"]);
            }}
          >
            <option value="signed_in">{t("accessSignedIn")}</option>
            <option value="anonymous">{t("accessAnonymous")}</option>
          </NativeSelect>
        </Label>
        {access === "anonymous" ? (
          <div className="space-y-2 rounded-lg border border-warning/60 bg-warning/5 p-3">
            <Label>
              {t("guestUser")}
              <NativeSelect required value={guest} onChange={(ev) => setGuest(ev.target.value)}>
                <option value="">{t("chooseUser")}</option>
                {listing.users.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.name}
                  </option>
                ))}
              </NativeSelect>
            </Label>
            <p className="flex items-start gap-2 text-xs">
              <TriangleAlert className="mt-0.5 size-3.5 shrink-0 text-warning" />
              <span>{t("anonymousWarning")}</span>
            </p>
          </div>
        ) : null}
        <div className="space-y-1.5">
          <div className="text-sm font-medium">{t("whoMayUse")}</div>
          <AudiencePicker
            value={available}
            onChange={setAvailable}
            what={t("audienceWhat")}
            groups={listing.groups}
            adminsDisabled={access === "anonymous"}
            adminsDisabledHint={t("adminsNotForAnonymous")}
          />
          <Hint className="block">{t("whoMayUseHint")}</Hint>
        </div>
        <Label>
          {t("sites")}
          <Textarea required rows={2} className="font-mono text-xs md:text-xs" value={origins} onChange={(ev) => setOrigins(ev.target.value)} placeholder="https://contoso.sharepoint.com" />
          <Hint>{t("sitesHint")}</Hint>
        </Label>
        <Label>
          {t("greeting")}
          <Input value={greeting} onChange={(ev) => setGreeting(ev.target.value)} placeholder={t("greetingPlaceholder")} />
        </Label>
        <div className="space-y-2">
          <div className="text-sm font-medium">{t("visitorsMaySend")}</div>
          <label className="flex items-center gap-2 text-sm">
            <Switch checked={allowImages} onCheckedChange={setAllowImages} aria-label={t("images")} /> {t("imagesLabel")}
          </label>
          <label className="flex items-center gap-2 text-sm">
            <Switch checked={allowVoice} onCheckedChange={setAllowVoice} aria-label={t("microphone")} /> {t("microphoneLabel")}
          </label>
          <Hint className="block">{t("sendHint")}</Hint>
        </div>
        <div className="space-y-1.5">
          <div className="text-sm font-medium">{t("fixedValues")}</div>
          {statics.map(([k, v], i) => (
            <div key={i} className="flex gap-2">
              <Input className="w-40 font-mono text-xs" value={k} placeholder="site" onChange={(ev) => setStatics((all) => all.map((s, j) => (j === i ? [ev.target.value, s[1]] : s)))} />
              <Input className="flex-1" value={v} placeholder="QMS" onChange={(ev) => setStatics((all) => all.map((s, j) => (j === i ? [s[0], ev.target.value] : s)))} />
              <Button type="button" variant="ghost" onClick={() => setStatics((all) => all.filter((_, j) => j !== i))}>
                {c("remove")}
              </Button>
            </div>
          ))}
          <Button type="button" size="sm" variant="outline" onClick={() => setStatics((all) => [...all, ["", ""]])}>
            <Plus /> {t("value")}
          </Button>
          <Hint className="block">{t("fixedValuesHint")}</Hint>
        </div>
        <Label>
          {t("pageValues")}
          <Textarea spellCheck={false} rows={8} className="font-mono text-xs md:text-xs" value={fields} onChange={(ev) => setFields(ev.target.value)} />
          <Hint>{t("pageValuesHint")}</Hint>
        </Label>
        <Appearance look={look} set={setLookValue} />
        <div className="flex flex-wrap items-end gap-4">
          <Label className="w-40">
            {t("signInHours")}
            <Input type="number" min={1} max={720} value={hours} onChange={(ev) => setHours(ev.target.value)} />
          </Label>
          <label className="flex h-9 items-center gap-2 text-sm">
            <Switch checked={enabled} onCheckedChange={setEnabled} aria-label={t("embedOn")} /> {enabled ? c("on") : c("off")}
          </label>
        </div>
        {e ? (
          <>
            <Label>
              {t("asFrame")}
              <Textarea readOnly rows={3} className="font-mono text-xs md:text-xs" value={frameSnippet(e)} />
              <Hint>{t("asFrameHint")}</Hint>
            </Label>
            <Label>
              {t("asScript")}
              <Textarea readOnly rows={3} className="font-mono text-xs md:text-xs" value={scriptSnippet(e)} />
              <Hint>{t("asScriptHint")}</Hint>
            </Label>
            <div className="space-y-1.5">
              <Button type="button" size="sm" variant="outline" onClick={() => copyInline(e)}>
                <Copy /> {t("copyInline")}
              </Button>
              <Hint className="block">{t("copyInlineHint")}</Hint>
            </div>
          </>
        ) : null}
      </div>
      <div className="flex gap-2 border-t p-4 pb-[calc(env(safe-area-inset-bottom)+1rem)]">
        <Button type="submit" disabled={busy} className="flex-1 sm:flex-none">
          {busy ? <Loader2 className="animate-spin" /> : null}
          {e ? c("save") : c("create")}
        </Button>
        <Button type="button" variant="outline" onClick={onDone}>
          {c("cancel")}
        </Button>
        {e ? <HistoryButton kind="embeds" id={e.name} onRestored={onDone} /> : null}
        <span className="flex-1" />
        {e ? (
          <Button type="button" variant="ghost" className="text-destructive" onClick={remove}>
            {c("delete")}
          </Button>
        ) : null}
      </div>
    </form>
  );
}

/** The look of the frame and of the script's chat button. */
function Appearance({
  look,
  set,
}: {
  look: EmbedAppearanceSettings;
  set: <K extends keyof EmbedAppearanceSettings>(key: K, value: EmbedAppearanceSettings[K]) => void;
}) {
  const m = useT(settingsEmbedsMessages);
  return (
    <div className="space-y-3 rounded-lg border p-3">
      <div className="text-sm font-medium">{m("design")}</div>
      <div className="flex flex-wrap gap-3">
        <Label className="w-40">
          {m("lightOrDark")}
          <NativeSelect value={look.mode} onChange={(ev) => set("mode", ev.target.value as EmbedAppearanceSettings["mode"])}>
            <option value="system">{m("asDevice")}</option>
            <option value="light">{m("light")}</option>
            <option value="dark">{m("dark")}</option>
          </NativeSelect>
        </Label>
        <div className="space-y-1.5">
          <div className="text-sm font-medium">{m("colour")}</div>
          <div className="flex flex-wrap gap-1.5">
            {THEMES.map((t) => (
              <button
                key={t.id}
                type="button"
                title={t.label}
                aria-label={t.label}
                aria-pressed={look.accent === t.id}
                onClick={() => set("accent", t.id)}
                className={cn(`theme-${t.id}`, "size-7 rounded-full bg-primary ring-offset-2 ring-offset-background", look.accent === t.id && "ring-2 ring-ring")}
              />
            ))}
          </div>
        </div>
      </div>
      <label className="flex items-center gap-2 text-sm">
        <Switch checked={look.show_header} onCheckedChange={(v) => set("show_header", v)} aria-label={m("titleBar")} /> {m("titleBarLabel")}
      </label>
      <Label>
        {m("messageHint")}
        <Input value={look.placeholder} maxLength={100} onChange={(ev) => set("placeholder", ev.target.value)} placeholder={m("messagePlaceholder")} />
      </Label>
      <div className="space-y-2 border-t pt-3">
        <div className="text-sm font-medium">{m("chatButton")}</div>
        <div className="flex flex-wrap items-end gap-3">
          <Label className="w-40">
            {m("label")}
            <Input value={look.button_label} maxLength={40} onChange={(ev) => set("button_label", ev.target.value)} />
          </Label>
          <Label className="w-28">
            {m("colour")}
            <Input type="color" className="h-9 p-1" value={look.button_color} onChange={(ev) => set("button_color", ev.target.value)} />
          </Label>
          <Label className="w-32">
            {m("position")}
            <NativeSelect value={look.button_position} onChange={(ev) => set("button_position", ev.target.value as "right" | "left")}>
              <option value="right">{m("bottomRight")}</option>
              <option value="left">{m("bottomLeft")}</option>
            </NativeSelect>
          </Label>
          <span
            className="flex size-12 items-center justify-center rounded-full text-white shadow-md"
            style={{ background: look.button_color }}
            title={look.button_label}
          >
            <MessageSquare className="size-5" />
          </span>
        </div>
        <div className="flex flex-wrap gap-3">
          <Label className="w-32">
            {m("panelWidth")}
            <Input type="number" min={280} max={1200} value={look.panel_width} onChange={(ev) => set("panel_width", Number(ev.target.value) || 400)} />
          </Label>
          <Label className="w-32">
            {m("panelHeight")}
            <Input type="number" min={320} max={1400} value={look.panel_height} onChange={(ev) => set("panel_height", Number(ev.target.value) || 640)} />
          </Label>
        </div>
        <Hint className="block">{m("buttonHint")}</Hint>
      </div>
    </div>
  );
}
