import { useQuery, useQueryClient } from "@tanstack/react-query";
import { FitAddon } from "@xterm/addon-fit";
import { Terminal } from "@xterm/xterm";
import "@xterm/xterm/css/xterm.css";
import { AlertTriangle, Plug, Unplug } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { ErrorBox, Loading } from "@/components/page";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Switch } from "@/components/ui/switch";
import { useT } from "@/i18n/i18n";
import { settingsShellMessages } from "@/i18n/messages/settings-shell";
import { api, type SettingsSections } from "@/lib/api";
import { useUnsaved } from "@/lib/router";

type Status = "idle" | "connecting" | "open" | "closed";

/** A terminal into ai-os's own container, for administrators: the switch is
 * `shell.enabled` in aios.yaml, the session a WebSocket (`/api/shell`). */
export function ShellPanel() {
  const { data, isLoading, error } = useQuery({
    queryKey: ["settings-sections"],
    queryFn: () => api<SettingsSections>("GET", "/api/settings/sections"),
  });
  const queryClient = useQueryClient();
  const t = useT(settingsShellMessages);
  const [busy, setBusy] = useState(false);
  if (isLoading) return <Loading />;
  if (error || !data) return <ErrorBox error={error} />;
  const value = data.sections.shell?.value as { enabled?: boolean; idle_minutes?: number } | null | undefined;
  const on = value?.enabled === true;
  const toggle = async (enabled: boolean) => {
    setBusy(true);
    try {
      const { enabled: _, ...rest } = value ?? {};
      const next = enabled ? { ...rest, enabled: true } : Object.keys(rest).length ? rest : null;
      await api("PUT", "/api/settings/sections/shell", { value: next });
      await queryClient.invalidateQueries({ queryKey: ["settings-sections"] });
      toast.success(enabled ? t("switchedOn") : t("switchedOff"));
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="space-y-4">
      <Card className="max-w-3xl">
        <CardHeader className="flex-row items-start gap-3">
          <div className="flex-1">
            <CardTitle>{t("title")}</CardTitle>
            <CardDescription>{t("description")}</CardDescription>
          </div>
          <Switch checked={on} disabled={busy} onCheckedChange={(v) => void toggle(v)} aria-label={t("title")} />
        </CardHeader>
        <CardContent>
          <p className="flex gap-2 text-sm text-muted-foreground">
            <AlertTriangle className="mt-0.5 size-4 shrink-0 text-warning" />
            {t("warning")}
          </p>
        </CardContent>
      </Card>
      {on ? <ShellTerminal /> : null}
    </div>
  );
}

function ShellTerminal() {
  const t = useT(settingsShellMessages);
  const host = useRef<HTMLDivElement>(null);
  const terminal = useRef<Terminal | null>(null);
  const socket = useRef<WebSocket | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  useUnsaved(status === "open");

  useEffect(() => {
    const term = new Terminal({
      cursorBlink: true,
      fontFamily: "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace",
      fontSize: 13,
      scrollback: 5000,
      theme: { background: "#0b0d10" },
    });
    const fit = new FitAddon();
    term.loadAddon(fit);
    term.open(host.current!);
    fit.fit();
    terminal.current = term;
    const encoder = new TextEncoder();
    const keys = term.onData((data) => {
      const ws = socket.current;
      if (ws?.readyState === WebSocket.OPEN) ws.send(encoder.encode(data));
    });
    const sizes = term.onResize(({ cols, rows }) => {
      const ws = socket.current;
      if (ws?.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ cols, rows }));
    });
    const observer = new ResizeObserver(() => fit.fit());
    observer.observe(host.current!);
    return () => {
      observer.disconnect();
      keys.dispose();
      sizes.dispose();
      socket.current?.close();
      socket.current = null;
      term.dispose();
      terminal.current = null;
    };
  }, []);

  const connect = () => {
    const term = terminal.current;
    if (!term) return;
    term.reset();
    setStatus("connecting");
    const scheme = window.location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${scheme}://${window.location.host}/api/shell?cols=${term.cols}&rows=${term.rows}`);
    ws.binaryType = "arraybuffer";
    let opened = false;
    ws.onopen = () => {
      opened = true;
      setStatus("open");
      term.focus();
    };
    ws.onmessage = (event) => {
      if (event.data instanceof ArrayBuffer) term.write(new Uint8Array(event.data));
    };
    ws.onclose = (event) => {
      if (socket.current !== ws) return;
      socket.current = null;
      setStatus("closed");
      term.write(`\r\n\x1b[2m${event.reason || t(opened ? "ended" : "failed")}\x1b[0m\r\n`);
    };
    socket.current = ws;
  };

  const disconnect = () => socket.current?.close();

  return (
    <Card>
      <CardHeader className="flex-row items-center gap-3">
        <div className="flex-1">
          <CardTitle>{t("terminal")}</CardTitle>
          <CardDescription>{t(`status_${status}`)}</CardDescription>
        </div>
        {status === "open" || status === "connecting" ? (
          <Button variant="outline" onClick={disconnect}>
            <Unplug /> {t("disconnect")}
          </Button>
        ) : (
          <Button onClick={connect}>
            <Plug /> {t("connect")}
          </Button>
        )}
      </CardHeader>
      <CardContent>
        <div ref={host} className="h-[60vh] min-h-64 overflow-hidden rounded-lg bg-[#0b0d10] p-2" />
      </CardContent>
    </Card>
  );
}
