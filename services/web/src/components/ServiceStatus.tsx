"use client";

import { useCallback, useEffect, useState } from "react";

type HealthState = "checking" | "online" | "offline";

export default function ServiceStatus() {
  const apiBase = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";
  const [status, setStatus] = useState<HealthState>("checking");

  const checkHealth = useCallback(async () => {
    try {
      const response = await fetch(`${apiBase}/api/health`, { cache: "no-store" });
      setStatus(response.ok ? "online" : "offline");
    } catch {
      setStatus("offline");
    }
  }, [apiBase]);

  useEffect(() => {
    checkHealth();
    const timer = setInterval(checkHealth, 10000);
    return () => clearInterval(timer);
  }, [checkHealth]);

  const stateView = {
    checking: { dot: "bg-rose-400", label: "API недоступен" },
    online: { dot: "bg-emerald-400", label: "API онлайн" },
    offline: { dot: "bg-rose-400", label: "API недоступен" }
  }[status];

  return (
    <div className="pointer-events-none fixed bottom-4 left-4 z-30">
      <div className="inline-flex items-center gap-2 rounded-full border border-white/10 bg-slate-950/85 px-3 py-1.5 text-xs text-slate-100 backdrop-blur">
        <span className={`h-2.5 w-2.5 rounded-full ${stateView.dot}`} />
        <span>{stateView.label}</span>
      </div>
    </div>
  );
}
