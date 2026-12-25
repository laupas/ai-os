import { useState } from "react";
import { CheckRow } from "@/components/ui/checkbox";
import { Hint } from "@/components/ui/input";
import { useT } from "@/i18n/i18n";
import { audiencePickerMessages } from "@/i18n/messages/audience-picker";
import { commonMessages } from "@/i18n/messages/common";
import type { AudienceGroup } from "@/lib/api";
import { useTeams } from "@/lib/use-teams";

/** Which groups an agent or connector is available to: administrators only (null), everyone, or chosen groups
 * and teams. Administrators always are; the server enforces it on every turn and tool call. `groups` are the
 * ones the caller may choose (the server says which, and checks it again on save); the teams are those of
 * /api/teams: all for an administrator, otherwise the caller's own. */
export function AudiencePicker({
  value,
  onChange,
  what,
  groups: offered,
  adminsDisabled = false,
  adminsDisabledHint,
}: {
  value: string[] | null;
  onChange: (v: string[] | null) => void;
  what: string;
  groups: AudienceGroup[];
  /** Hide "administrators only" as a valid choice (e.g. an anonymous embed, whose
   * guest user is never an administrator). The radio is shown disabled with a hint. */
  adminsDisabled?: boolean;
  adminsDisabledHint?: string;
}) {
  const t = useT(audiencePickerMessages);
  const common = useT(commonMessages);
  const everyone = value?.includes("everyone") ?? false;
  // An empty choice means administrators only too, but stays on "chosen" while picking.
  const [picking, setPicking] = useState(Boolean(value?.length) && !everyone);
  const mode = everyone ? "everyone" : picking ? "chosen" : "admins";
  const chosen = new Set(value ?? []);
  const toggle = (entry: string, on: boolean) => {
    const next = new Set(chosen);
    next.delete("everyone");
    if (on) next.add(entry);
    else next.delete(entry);
    onChange([...next]);
  };
  const [search, setSearch] = useState("");
  const wanted = search.trim().toLowerCase();
  const groups = offered.filter((g) => !wanted || `${g.name} ${g.id}`.toLowerCase().includes(wanted));
  const { data: allTeams = [] } = useTeams();
  const teams = allTeams.filter((team) => !wanted || `${team.name} ${team.id}`.toLowerCase().includes(wanted));
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm">
        <label className={`flex items-center gap-2 ${adminsDisabled ? "opacity-50" : ""}`}>
          <input
            type="radio"
            checked={mode === "admins"}
            disabled={adminsDisabled}
            onChange={() => {
              setPicking(false);
              onChange(null);
            }}
          />{" "}
          {t("adminsOnly")}
        </label>
        <label className="flex items-center gap-2">
          <input
            type="radio"
            checked={mode === "everyone"}
            onChange={() => {
              setPicking(false);
              onChange(["everyone"]);
            }}
          />{" "}
          {common("everyone")}
        </label>
        <label className="flex items-center gap-2">
          <input
            type="radio"
            checked={mode === "chosen"}
            onChange={() => {
              setPicking(true);
              onChange([]);
            }}
          />{" "}
          {t("chosen")}
        </label>
      </div>
      {adminsDisabled && adminsDisabledHint ? <Hint className="block">{adminsDisabledHint}</Hint> : null}
      {mode === "chosen" ? (
        <div className="space-y-2">
          {offered.length + allTeams.length > 8 ? <input className="w-full rounded-md border bg-transparent px-2 py-1 text-sm" value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t("searchPlaceholder")} /> : null}
          {allTeams.length ? <div className="text-xs font-medium text-muted-foreground">{t("groups")}</div> : null}
          <div className="grid gap-x-4 sm:grid-cols-2">
            {groups.map((g) => (
              <CheckRow key={g.id} label={g.name} hint={g.description || undefined} checked={chosen.has(`group:${g.id}`)} onChange={(on) => toggle(`group:${g.id}`, on)} />
            ))}
          </div>
          {teams.length ? (
            <>
              <div className="text-xs font-medium text-muted-foreground">{t("teams")}</div>
              <div className="grid gap-x-4 sm:grid-cols-2">
                {teams.map((team) => (
                  <CheckRow key={team.id} label={team.name} hint={team.description || undefined} checked={chosen.has(`team:${team.id}`)} onChange={(on) => toggle(`team:${team.id}`, on)} />
                ))}
              </div>
            </>
          ) : null}
          {offered.length + allTeams.length === 0 ? <p className="text-xs text-muted-foreground">{t("noneToChoose")}</p> : null}
        </div>
      ) : null}
      <Hint>
        {t("hint", { what })}
      </Hint>
    </div>
  );
}
