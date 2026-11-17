import type { UpdateCheckResponse } from "@/lib/api";
import { Link } from "react-router";

interface VersionProps {
  version?: string;
  runtime?: string;
}

export function SystemVersionDetails({ version, runtime }: VersionProps) {
  return <span>v{version ?? "—"}{runtime && <span className="ml-2 text-xs text-muted-foreground">Hermes v{runtime}</span>}</span>;
}

interface ManagedUpdateNoticeProps {
  info: UpdateCheckResponse | null;
}

export function ManagedUpdateNotice({ info }: ManagedUpdateNoticeProps) {
  if (info?.install_method !== "sci-distribution" || !info.message) return null;
  return <p role="status" className="mt-3 border-t border-border pt-3 text-xs text-muted-foreground">{info.message} <Link to="/manual" className="underline">Upgrade instructions</Link></p>;
}
