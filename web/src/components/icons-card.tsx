import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Save } from "lucide-react";
import { useDeferredValue, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { useT } from "@/i18n/i18n";
import { commonMessages } from "@/i18n/messages/common";
import { iconsCardMessages } from "@/i18n/messages/icons-card";
import { api, type SettingsSections } from "@/lib/api";
import { useUnsaved } from "@/lib/router";
import { cn } from "@/lib/utils";

// The icons in front of what ai-os writes itself: `icons` in aios.yaml, saved like
// any other section (a commit, applied at once). Each is a Slack shortcode; the
// preview is what Teams shows for it, from /api/settings/emoji.

type Text = keyof (typeof iconsCardMessages)["en"];
type Section = SettingsSections["sections"][string];

/** The icons in the order of the model, as the console names them (message keys). */
const ICONS: { key: string; label: Text }[] = [
  { key: "started", label: "started" },
  { key: "trigger", label: "trigger" },
  { key: "webhook", label: "webhook" },
  { key: "workflow", label: "workflow" },
  { key: "background_agent", label: "backgroundAgent" },
  { key: "update_available", label: "updateAvailable" },
  { key: "store_updated", label: "storeUpdated" },
  { key: "store_failed", label: "storeFailed" },
  { key: "store_available", label: "storeAvailable" },
  { key: "approval", label: "approval" },
  { key: "working", label: "working" },
  { key: "done", label: "done" },
  { key: "voice", label: "voice" },
];

interface Row {
  on: boolean;
  code: string;
}

const clean = (code: string) => code.trim().replace(/^:+|:+$/g, "");

export function IconsCard({ section }: { section: Section }) {
  const t = useT(iconsCardMessages);
  const common = useT(commonMessages);
  const queryClient = useQueryClient();
  const target = section.schema.$ref ? section.schema.$defs[String(section.schema.$ref).split("/").pop()!] : section.schema;
  const defaults: Record<string, string> = Object.fromEntries(ICONS.map(({ key }) => [key, String(target.properties?.[key]?.default ?? "")]));
  const saved = (section.value && typeof section.value === "object" ? section.value : {}) as Record<string, string | null>;
  const initial: Record<string, Row> = Object.fromEntries(
    ICONS.map(({ key }) => {
      const value = saved[key];
      const off = value !== undefined && clean(value ?? "") === "";
      const code = off || value === undefined || clean(value ?? "") === defaults[key] ? "" : clean(value ?? "");
      return [key, { on: !off, code }];
    }),
  );
  const [rows, setRows] = useState(initial);
  const set = (key: string, row: Partial<Row>) => setRows((r) => ({ ...r, [key]: { ...r[key], ...row } }));

  const value: Record<string, string> = {};
  for (const { key } of ICONS) {
    const row = rows[key];
    if (!row.on) value[key] = "";
    else if (clean(row.code) && clean(row.code) !== defaults[key]) value[key] = clean(row.code);
  }
  const dirty = JSON.stringify(rows) !== JSON.stringify(initial);
  useUnsaved(dirty);

  const shown = ICONS.map(({ key }) => clean(rows[key].code) || defaults[key]);
  const names = useDeferredValue([...new Set(shown.filter(Boolean))].sort().join(","));
  const preview = useQuery({
    queryKey: ["emoji", names],
    queryFn: () => api<{ emoji: Record<string, string | null> }>("GET", `/api/settings/emoji?names=${encodeURIComponent(names)}`),
    enabled: names !== "",
    placeholderData: (previous) => previous,
  });

  const save = useMutation({
    mutationFn: () => api("PUT", "/api/settings/sections/icons", { value: Object.keys(value).length ? value : null }),
    onSuccess: () => {
      toast.success(t("saved"));
      void queryClient.invalidateQueries({ queryKey: ["settings-sections"] });
    },
    onError: (e) => toast.error(e.message),
  });

  return (
    <Card className="max-w-3xl space-y-4 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex-1">
          <div className="font-medium">{t("title")}</div>
          <p className="text-sm text-muted-foreground">{t("description")}</p>
        </div>
        <Button size="sm" onClick={() => save.mutate()} disabled={!dirty || save.isPending}>
          <Save /> {common("save")}
        </Button>
      </div>
      <div className="divide-y rounded-lg border">
        {ICONS.map(({ key, label }, index) => {
          const row = rows[key];
          const code = shown[index];
          const character = preview.data?.emoji[code];
          return (
            <div key={key} className="flex flex-wrap items-center gap-3 p-3 sm:flex-nowrap">
              <Switch checked={row.on} onCheckedChange={(on) => set(key, { on })} aria-label={t("show", { label: t(label) })} />
              <div className="min-w-0 flex-1 text-sm font-medium">{t(label)}</div>
              <Input
                className="w-56 font-mono text-sm"
                placeholder={defaults[key]}
                value={row.code}
                disabled={!row.on}
                aria-label={t("shortcode", { label: t(label) })}
                onChange={(e) => set(key, { code: e.target.value })}
              />
              <span
                className={cn("w-10 text-center text-2xl leading-none", !row.on && "opacity-30")}
                title={character === null ? t("unknown") : `:${code}:`}
              >
                {row.on ? (character ?? (character === null ? <span className="text-base text-destructive">?</span> : "")) : "–"}
              </span>
            </div>
          );
        })}
      </div>
      <p className="text-xs text-muted-foreground">{t("hint")}</p>
    </Card>
  );
}
