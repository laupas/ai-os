import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { AudiencePicker } from "@/components/audience-picker";
import { RenameButton } from "@/components/rename-button";
import { Button } from "@/components/ui/button";
import { Hint, Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import { SheetDescription, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { Switch } from "@/components/ui/switch";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { storagePageMessages } from "@/i18n/messages/storage-page";
import { api, type StorageAccessLevel, type StorageRow, type StoragesData, type SyncCheck } from "@/lib/api";
import { href } from "@/lib/router";
import { storageApi } from "./storage-paths";

const LEVELS = { none: "accessNone", read: "accessRead", ask: "accessAsk", write: "accessWrite" } as const;
type Level = keyof typeof LEVELS;

/** A storage's settings, for administrators: who reads it, who changes it, how far each agent reaches. */
export function StorageForm({ data, row, onDone }: { data: StoragesData; row: StorageRow | null; onDone: () => void }) {
  const t = useT(storagePageMessages);
  const c = useT(commonMessages);
  const [name, setName] = useState("");
  const [title, setTitle] = useState(row?.title ?? "");
  const [description, setDescription] = useState(row?.description ?? "");
  const [readers, setReaders] = useState<string[] | null>(row?.available_to ?? null);
  const [writers, setWriters] = useState<string[] | null>(row?.writers ?? null);
  const [agents, setAgents] = useState<Record<string, Level>>({ ...(row?.agents ?? {}) });
  const [maxMb, setMaxMb] = useState(row?.max_mb ? String(row.max_mb) : "");
  const connectors = data.sync_connectors ?? [];
  const [mirror, setMirror] = useState(Boolean(row?.sync));
  const [connector, setConnector] = useState(row?.sync?.connector ?? connectors[0] ?? "");
  const [url, setUrl] = useState(row?.sync?.url ?? "");
  const [include, setInclude] = useState((row?.sync?.include ?? []).filter((p) => p !== "**/*").join("\n"));
  // The folder's address says its service; the connectors that read it come from there.
  const address = url.trim();
  const { data: check } = useQuery({
    queryKey: ["sync-check", address],
    queryFn: () => api<SyncCheck>("GET", `/api/storages/sync-check?url=${encodeURIComponent(address)}`),
    enabled: mirror && address.startsWith("https://"),
  });
  const candidates = check?.connectors.map((x) => x.name) ?? [];
  useEffect(() => {
    if (candidates.length && !candidates.includes(connector)) setConnector(candidates[0]);
  }, [candidates, connector]);
  const [busy, setBusy] = useState(false);

  const save = async () => {
    const granted = Object.fromEntries(Object.entries(agents).filter(([, level]) => level !== "none")) as Record<string, StorageAccessLevel>;
    const body = {
      title: title.trim(),
      description: description.trim(),
      available_to: readers && readers.length ? readers : null,
      writers: writers && writers.length ? writers : null,
      agents: granted,
      max_mb: maxMb.trim() ? Number(maxMb) : null,
      sync: mirror
        ? {
            connector,
            url: url.trim(),
            include: include.split("\n").map((p) => p.trim()).filter(Boolean).length
              ? include.split("\n").map((p) => p.trim()).filter(Boolean)
              : ["**/*"],
          }
        : null,
    };
    setBusy(true);
    try {
      if (row) await api("PUT", storageApi(row.name), body);
      else await api("POST", "/api/storages", { ...body, name: name.trim() });
      toast.success(t("saved"));
      onDone();
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form
      className="space-y-4 p-4 md:p-6"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      <SheetHeader className="p-0">
        <SheetTitle className="flex items-center gap-2">
          {row ? row.title : t("newStorage")}
          {row ? <RenameButton kind="storage" name={row.name} size="icon" onRenamed={() => onDone()} /> : null}
        </SheetTitle>
        <SheetDescription>{t("formDescription")}</SheetDescription>
      </SheetHeader>
      {row ? null : (
        <Label>
          {c("name")}
          <Input required pattern="[a-z][a-z0-9\-]{0,40}" placeholder="quality" value={name} onChange={(e) => setName(e.target.value)} />
          <Hint>{t("nameHint")}</Hint>
        </Label>
      )}
      <Label>
        {t("titleLabel")}
        <Input required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Quality" />
      </Label>
      <Label>
        {c("description")}
        <Textarea rows={2} value={description} onChange={(e) => setDescription(e.target.value)} placeholder={t("descriptionPlaceholder")} />
        <Hint>{t("descriptionHint")}</Hint>
      </Label>
      <div className="space-y-1">
        <div className="text-sm font-medium">{t("readers")}</div>
        <AudiencePicker value={readers} onChange={setReaders} what={t("readersWhat")} groups={data.groups ?? []} />
        <Hint>{t("readersHint")}</Hint>
      </div>
      <div className="space-y-1">
        <div className="text-sm font-medium">{t("writers")}</div>
        <AudiencePicker value={writers} onChange={setWriters} what={t("writersWhat")} groups={data.groups ?? []} />
        <Hint>{t("writersHint")}</Hint>
      </div>
      <div className="space-y-2">
        <div className="text-sm font-medium">{t("agents")}</div>
        <div className="divide-y rounded-lg border">
          {(data.agents ?? []).map((a) => (
            <div key={a} className="flex items-center gap-3 px-3 py-1.5 text-sm">
              <span className="min-w-0 flex-1 truncate font-mono text-xs">{a}</span>
              <NativeSelect className="w-52" value={agents[a] ?? "none"} onChange={(e) => setAgents((all) => ({ ...all, [a]: e.target.value as Level }))}>
                {(Object.keys(LEVELS) as Level[]).map((level) => (
                  <option key={level} value={level}>
                    {t(LEVELS[level])}
                  </option>
                ))}
              </NativeSelect>
            </div>
          ))}
        </div>
        <Hint>{t("agentsHint")}</Hint>
      </div>
      <fieldset className="space-y-3 rounded-lg border p-4">
        <legend className="px-1 text-sm font-medium">{t("mirror")}</legend>
        <label className="flex items-center gap-3 text-sm font-medium">
          <Switch checked={mirror} onCheckedChange={setMirror} disabled={!connectors.length && !mirror} />
          {t("mirrorSwitch")}
        </label>
        <Hint className="block">{connectors.length ? t("mirrorHint") : t("mirrorNoConnector")}</Hint>
        {mirror ? (
          <>
            <Label>
              {t("mirrorUrl")}
              <Input required className="font-mono text-xs" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://contoso.sharepoint.com/sites/QMS/Shared%20Documents/Released" />
              <Hint>{t("mirrorUrlHint")}</Hint>
            </Label>
            {check?.problem ? <Hint className="block text-destructive">{check.problem}</Hint> : null}
            {candidates.length === 1 ? (
              <Hint className="block">{t("mirrorReadsWith", { service: check?.service ?? "", name: candidates[0] })}</Hint>
            ) : null}
            {candidates.length > 1 ? (
              <Label>
                {t("mirrorConnector")}
                <NativeSelect value={connector} onChange={(e) => setConnector(e.target.value)}>
                  {candidates.map((name) => (
                    <option key={name} value={name}>
                      {name}
                    </option>
                  ))}
                </NativeSelect>
              </Label>
            ) : null}
            <Label>
              {t("mirrorInclude")}
              <Textarea rows={2} className="font-mono text-xs md:text-xs" value={include} onChange={(e) => setInclude(e.target.value)} placeholder={"**/*.pdf\n**/*.docx"} />
              <Hint>{t("mirrorIncludeHint")}</Hint>
            </Label>
            <Hint className="block">
              {t("mirrorTrigger")}{" "}
              <a className="underline" href={href("triggers")}>
                {t("openTriggers")}
              </a>
            </Hint>
          </>
        ) : null}
      </fieldset>
      <Label>
        {t("maxMb")}
        <Input type="number" min={1} value={maxMb} onChange={(e) => setMaxMb(e.target.value)} className="w-32" />
        <Hint>{t("maxMbHint")}</Hint>
      </Label>
      <Button type="submit" disabled={busy}>
        {c("save")}
      </Button>
    </form>
  );
}
