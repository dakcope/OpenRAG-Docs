"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { CircleHelp, X } from "lucide-react";

export default function Navbar() {
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const rawInterval = process.env.NEXT_PUBLIC_WORKER_INTERVAL_SECONDS || "60";
  const intervalSeconds = Number.parseInt(rawInterval, 10) || 60;

  const intervalLabel = useMemo(() => {
    if (intervalSeconds >= 60) {
      const minutes = Math.floor(intervalSeconds / 60);
      const seconds = intervalSeconds % 60;
      if (seconds === 0) {
        return `${minutes} мин`;
      }
      return `${minutes} мин ${seconds} сек`;
    }
    return `${intervalSeconds} сек`;
  }, [intervalSeconds]);

  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      if (!containerRef.current) {
        return;
      }
      if (!containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  return (
    <div ref={containerRef} className="fixed right-4 top-4 z-40">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-label="Помощь"
        className="inline-flex h-10 w-10 items-center justify-center rounded-full border border-white/15 bg-slate-900/80 text-slate-100 backdrop-blur transition hover:border-white/25 hover:bg-slate-800/90"
      >
        <CircleHelp className="h-5 w-5" />
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-[22rem] rounded-2xl border border-white/10 bg-slate-950/95 p-4 shadow-2xl">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Помощь</h2>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Закрыть помощь"
              className="rounded-full p-1 text-slate-400 transition hover:bg-white/10 hover:text-rose-300"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
          <div className="space-y-3 text-sm text-slate-300">
            <p>
              Документы обновляются автоматически с интервалом <span className="text-slate-100">{intervalLabel}</span>.
            </p>
            <p>Поиск работает по содержимому, названию, пути и якорям. Результаты сортируются по релевантности.</p>
            <p>Якоря - это пользовательские ключевые слова и теги, которые улучшают поиск и подсказки.</p>
          </div>
        </div>
      )}
    </div>
  );
}
