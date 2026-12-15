import { CheckRow } from "@/components/ui/checkbox";
import { channelLabel } from "@/lib/channel-label";
import { cn } from "@/lib/utils";

/** A choice of chat channels, or none for "wherever": two options, and the channels
 * to tick under the second. `value` null is the first option. */
export function ChannelChoice({
  value,
  channels,
  onChange,
  labels,
}: {
  value: string[] | null;
  channels: string[];
  onChange: (next: string[] | null) => void;
  labels: { every: string; chosen: string; none: string };
}) {
  const chosen = value !== null;
  // A channel saved earlier stays visible while ticked, even if it is gone now.
  const shown = [...new Set([...channels, ...(value ?? [])])];
  const option = (on: boolean, label: string, pick: () => void) => (
    <button
      type="button"
      role="radio"
      aria-checked={on}
      onClick={pick}
      className={cn(
        "flex min-h-10 items-center rounded-xl border px-3 py-2 text-left text-sm font-medium transition-colors hover:bg-accent/50",
        on && "border-primary bg-primary/5 text-primary ring-2 ring-primary/30",
      )}
    >
      {label}
    </button>
  );
  return (
    <div className="space-y-2">
      <div role="radiogroup" className="grid gap-2 sm:grid-cols-2">
        {option(!chosen, labels.every, () => onChange(null))}
        {option(chosen, labels.chosen, () => onChange(value ?? []))}
      </div>
      {chosen ? (
        <div className="space-y-0.5 pl-1">
          {shown.map((name) => (
            <CheckRow
              key={name}
              label={channelLabel(name)}
              checked={value.includes(name)}
              onChange={(on) => onChange(on ? [...value, name] : value.filter((n) => n !== name))}
            />
          ))}
          {value.length === 0 ? <p className="text-xs text-muted-foreground">{labels.none}</p> : null}
        </div>
      ) : null}
    </div>
  );
}
