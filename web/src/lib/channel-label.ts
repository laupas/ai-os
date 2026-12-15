const LABELS: Record<string, string> = { slack: "Slack", teams: "Microsoft Teams", telegram: "Telegram", signal: "Signal", mail: "E-Mail", web: "Console" };

/** A channel's name as people know it; an unknown one with a capital letter. */
export function channelLabel(name: string): string {
  return LABELS[name] ?? name.charAt(0).toUpperCase() + name.slice(1);
}
