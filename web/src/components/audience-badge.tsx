import { Users } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { AudienceGroup } from "@/lib/api";
import { useTeams } from "@/lib/use-teams";

/** The facet value for who sees an agent or connector: the three choices of the AudiencePicker. */
export function audienceKind(availableTo: string[] | null | undefined): string {
  if (availableTo?.includes("everyone")) return "everyone";
  return availableTo?.length ? "chosen groups or teams" : "administrators only";
}

export const AUDIENCE_KINDS = ["administrators only", "everyone", "chosen groups or teams"];

/** Who sees an agent or connector, on its card: administrators only, everyone, or the groups and teams by name. */
export function AudienceBadge({ value, groups }: { value: string[] | null | undefined; groups: AudienceGroup[] }) {
  const { data: teams = [] } = useTeams();
  const kind = audienceKind(value);
  let label = kind === "everyone" ? "everyone" : "admins only";
  let title = kind === "everyone" ? "Everyone may use it." : "Only administrators may use it.";
  if (kind === "chosen groups or teams") {
    const names = (value ?? []).map((entry) => {
      const [type, id] = entry.split(":", 2);
      if (type === "group") return groups.find((g) => g.id === id)?.name ?? id;
      if (type === "team") return teams.find((t) => t.id === id)?.name ?? id;
      return entry;
    });
    label = names.length > 2 ? `${names.slice(0, 2).join(", ")} +${names.length - 2}` : names.join(", ");
    title = `Administrators and ${names.join(", ")}.`;
  }
  return (
    <Badge variant="outline" title={title} className="gap-1">
      <Users className="size-3" />
      {label}
    </Badge>
  );
}
