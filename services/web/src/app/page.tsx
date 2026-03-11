"use client";

import { FormEvent, KeyboardEvent, useEffect, useMemo, useRef, useState } from "react";
import { X } from "lucide-react";

import Toast from "@/components/Toast";

type SearchItem = {
  doc_id: string;
  filename: string;
  path: string;
  score?: number;
  highlight?: string[];
};

type SuggestionItem = {
  label: string;
  query: string;
};

type DocumentDetails = {
  doc_id: string;
  filename: string;
  path: string;
  mime: string | null;
  size_bytes: number | null;
  mtime: string | null;
  status: string;
};

type AnchorItem = {
  anchor_id: string;
  name: string;
};

type SearchState = "idle" | "loading" | "error" | "done";

function formatSize(sizeBytes: number | null): string {
  if (!sizeBytes || sizeBytes <= 0) return "-";
  const units = ["Б", "КБ", "МБ", "ГБ"];
  let value = sizeBytes;
  let unitIndex = 0;
  while (value >= 1024 && unitIndex < units.length - 1) {
    value /= 1024;
    unitIndex += 1;
  }
  return `${value.toFixed(unitIndex === 0 ? 0 : 1)} ${units[unitIndex]}`;
}

function formatDate(value: string | null): string {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "-";
  return new Intl.DateTimeFormat("ru-RU", {
    dateStyle: "medium",
    timeStyle: "short"
  }).format(date);
}

function stripHighlightTags(input: string): string {
  return input.replace(/<\/?em>/g, "").replace(/\s+/g, " ").trim();
}

export default function HomePage() {
  const apiBase = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";
  const [query, setQuery] = useState("");
  const [state, setState] = useState<SearchState>("idle");
  const [results, setResults] = useState<SearchItem[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedDoc, setSelectedDoc] = useState<DocumentDetails | null>(null);
  const [docLoading, setDocLoading] = useState(false);
  const [docError, setDocError] = useState(false);
  const [previewBlocked, setPreviewBlocked] = useState(false);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewOpen, setPreviewOpen] = useState(false);
  const [toastMessage, setToastMessage] = useState<string | null>(null);
  const toastTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const [anchors, setAnchors] = useState<AnchorItem[]>([]);
  const [anchorInput, setAnchorInput] = useState("");
  const [anchorSuggestions, setAnchorSuggestions] = useState<AnchorItem[]>([]);
  const [anchorsLoading, setAnchorsLoading] = useState(false);

  const [suggestions, setSuggestions] = useState<SuggestionItem[]>([]);
  const [showSuggestions, setShowSuggestions] = useState(false);
  const [activeSuggestionIndex, setActiveSuggestionIndex] = useState(-1);
  const suggestionsRef = useRef<HTMLFormElement | null>(null);

  const selectedSearchResult = useMemo(
    () => results.find((item) => item.doc_id === selectedId) || null,
    [results, selectedId]
  );

  const downloadUrl = selectedId ? `${apiBase}/api/files/${selectedId}/download` : null;

  const showToast = (message: string) => {
    if (toastTimerRef.current) {
      clearTimeout(toastTimerRef.current);
    }
    setToastMessage(message);
    toastTimerRef.current = setTimeout(() => {
      setToastMessage(null);
      toastTimerRef.current = null;
    }, 5000);
  };

  useEffect(() => {
    return () => {
      if (toastTimerRef.current) {
        clearTimeout(toastTimerRef.current);
      }
    };
  }, []);

  const runSearch = async (rawQuery: string) => {
    const q = rawQuery.trim();
    if (!q) {
      setResults([]);
      setSelectedId(null);
      setSelectedDoc(null);
      setState("idle");
      return;
    }

    setState("loading");
    setSelectedId(null);
    setSelectedDoc(null);
    setDocError(false);
    setPreviewBlocked(false);

    try {
      const response = await fetch(`${apiBase}/api/search?q=${encodeURIComponent(q)}`, {
        method: "GET",
        cache: "no-store"
      });
      if (!response.ok) {
        throw new Error("search failed");
      }
      const data = await response.json();
      const items: SearchItem[] = Array.isArray(data?.items) ? data.items : [];
      setResults(items);
      setState("done");
      setShowSuggestions(false);
    } catch {
      setResults([]);
      setState("error");
      setShowSuggestions(false);
    }
  };

  const loadAnchors = async (docId: string) => {
    setAnchorsLoading(true);
    try {
      const response = await fetch(`${apiBase}/api/documents/${docId}/anchors`, { cache: "no-store" });
      if (!response.ok) {
        throw new Error("anchors failed");
      }
      const data = await response.json();
      setAnchors(Array.isArray(data) ? data : []);
    } catch {
      setAnchors([]);
    } finally {
      setAnchorsLoading(false);
    }
  };

  const selectDocument = async (docId: string) => {
    setSelectedId(docId);
    setDocLoading(true);
    setDocError(false);
    setPreviewBlocked(false);
    setPreviewLoading(true);
    setAnchorInput("");
    setAnchorSuggestions([]);

    try {
      const response = await fetch(`${apiBase}/api/documents/${docId}`, {
        method: "GET",
        cache: "no-store"
      });
      if (!response.ok) {
        throw new Error("document fetch failed");
      }
      const data: DocumentDetails = await response.json();
      setSelectedDoc(data);
      window.dispatchEvent(
        new CustomEvent("document-selected", {
          detail: { doc_id: data.doc_id, filename: data.filename, path: data.path }
        })
      );
      await loadAnchors(docId);
    } catch {
      setSelectedDoc(null);
      setDocError(true);
    } finally {
      setDocLoading(false);
    }
  };

  const onSearch = async (event: FormEvent) => {
    event.preventDefault();
    await runSearch(query);
  };

  const handleSuggestionChoose = async (suggestion: SuggestionItem) => {
    setQuery(suggestion.query);
    setShowSuggestions(false);
    await runSearch(suggestion.query);
  };

  const onSearchKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (!showSuggestions || suggestions.length === 0) {
      if (event.key === "Escape") {
        setShowSuggestions(false);
      }
      return;
    }

    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActiveSuggestionIndex((prev) => (prev >= suggestions.length - 1 ? 0 : prev + 1));
      return;
    }

    if (event.key === "ArrowUp") {
      event.preventDefault();
      setActiveSuggestionIndex((prev) => (prev <= 0 ? suggestions.length - 1 : prev - 1));
      return;
    }

    if (event.key === "Enter" && activeSuggestionIndex >= 0) {
      event.preventDefault();
      void handleSuggestionChoose(suggestions[activeSuggestionIndex]);
      return;
    }

    if (event.key === "Escape") {
      event.preventDefault();
      setShowSuggestions(false);
      setActiveSuggestionIndex(-1);
    }
  };

  const handleDownload = async () => {
    if (!downloadUrl) {
      return;
    }

    try {
      const response = await fetch(downloadUrl, {
        method: "HEAD",
        cache: "no-store"
      });
      if (!response.ok) {
        throw new Error("download unavailable");
      }
      window.open(downloadUrl, "_blank", "noopener,noreferrer");
    } catch {
      showToast("Сейчас невозможно скачать файл. Попробуйте позже.");
    }
  };

  const mime = selectedDoc?.mime || "";
  const filename = selectedDoc?.filename || "";
  const extension = filename.split(".").pop()?.toLowerCase() || "";
  const isImage = mime.startsWith("image/");
  const isPdf = mime === "application/pdf" || extension === "pdf";
  const isOfficeDoc = ["docx", "pptx", "ppt"].includes(extension);

  const basePreviewUrl = selectedId
    ? isPdf
      ? `${apiBase}/api/files/${selectedId}/raw`
      : isOfficeDoc
        ? `${apiBase}/api/files/${selectedId}/preview.pdf`
        : null
    : null;

  const inlinePreviewUrl = basePreviewUrl
    ? `${basePreviewUrl}#toolbar=0&navpanes=0&scrollbar=0`
    : null;

  useEffect(() => {
    const verifyPreview = async () => {
      if (!basePreviewUrl) {
        setPreviewBlocked(false);
        setPreviewLoading(false);
        return;
      }

      setPreviewLoading(true);
      try {
        const response = await fetch(basePreviewUrl, { method: "HEAD", cache: "no-store" });
        if (!response.ok) {
          throw new Error("preview unavailable");
        }
        setPreviewBlocked(false);
      } catch {
        setPreviewBlocked(true);
        showToast("Сейчас невозможно открыть предпросмотр. Попробуйте позже.");
      } finally {
        setPreviewLoading(false);
      }
    };

    void verifyPreview();
  }, [basePreviewUrl]);

  useEffect(() => {
    const handler = (event: Event) => {
      const detail = (event as CustomEvent).detail;
      if (detail?.doc_id) {
        void selectDocument(detail.doc_id);
      }
    };
    window.addEventListener("chat-open-document", handler);
    return () => window.removeEventListener("chat-open-document", handler);
  }, []);

  useEffect(() => {
    const queryValue = anchorInput.trim();
    if (!queryValue) {
      setAnchorSuggestions([]);
      return;
    }

    const timer = setTimeout(async () => {
      try {
        const response = await fetch(`${apiBase}/api/anchors/suggest?q=${encodeURIComponent(queryValue)}`, {
          cache: "no-store"
        });
        if (!response.ok) {
          throw new Error("suggest failed");
        }
        const data = await response.json();
        setAnchorSuggestions(Array.isArray(data) ? data : []);
      } catch {
        setAnchorSuggestions([]);
      }
    }, 300);

    return () => clearTimeout(timer);
  }, [anchorInput, apiBase]);

  useEffect(() => {
    const queryValue = query.trim();
    if (!queryValue) {
      setSuggestions([]);
      setShowSuggestions(false);
      setActiveSuggestionIndex(-1);
      return;
    }

    const timer = setTimeout(async () => {
      try {
        const response = await fetch(
          `${apiBase}/api/search?q=${encodeURIComponent(queryValue)}&page=1&size=5`,
          { cache: "no-store" }
        );
        if (!response.ok) {
          throw new Error("suggest search failed");
        }
        const data = await response.json();
        const items: SearchItem[] = Array.isArray(data?.items) ? data.items : [];
        const nextSuggestions = items.slice(0, 5).map((item) => {
          const highlight = Array.isArray(item.highlight) && item.highlight.length > 0
            ? stripHighlightTags(item.highlight[0])
            : "";
          const label = highlight || item.filename || item.path;
          return { label, query: label };
        });
        setSuggestions(nextSuggestions);
        setShowSuggestions(nextSuggestions.length > 0);
        setActiveSuggestionIndex(-1);
      } catch {
        setSuggestions([]);
        setShowSuggestions(false);
        setActiveSuggestionIndex(-1);
      }
    }, 320);

    return () => clearTimeout(timer);
  }, [query, apiBase]);

  useEffect(() => {
    const handler = (event: MouseEvent) => {
      if (!suggestionsRef.current) {
        return;
      }
      if (!suggestionsRef.current.contains(event.target as Node)) {
        setShowSuggestions(false);
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  const addAnchor = async () => {
    if (!selectedId || !anchorInput.trim()) {
      return;
    }
    try {
      await fetch(`${apiBase}/api/documents/${selectedId}/anchors`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ anchors: [anchorInput.trim()] })
      });
      setAnchorInput("");
      await loadAnchors(selectedId);
    } catch {
      showToast("Не удалось добавить якорь.");
    }
  };

  const removeAnchor = async (anchorId: string) => {
    if (!selectedId) {
      return;
    }
    try {
      await fetch(`${apiBase}/api/documents/${selectedId}/anchors/${anchorId}`, {
        method: "DELETE"
      });
      await loadAnchors(selectedId);
    } catch {
      showToast("Не удалось удалить якорь.");
    }
  };

  useEffect(() => {
    const handler = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Escape") {
        setPreviewOpen(false);
      }
    };
    if (previewOpen) {
      window.addEventListener("keydown", handler);
    }
    return () => window.removeEventListener("keydown", handler);
  }, [previewOpen]);

  return (
    <section className="space-y-8 py-10">
      <Toast message={toastMessage} />

      {previewOpen && basePreviewUrl && (
        <div className="fixed inset-0 z-[80] flex items-center justify-center bg-black/70 p-6">
          <div className="relative h-full w-full max-w-6xl rounded-3xl border border-white/10 bg-slate-950/95 p-6 pt-16 shadow-2xl">
            <button
              type="button"
              onClick={() => setPreviewOpen(false)}
              aria-label="Закрыть предпросмотр"
              className="absolute right-5 top-4 z-20 rounded-full border border-white/15 bg-slate-900/85 p-2 text-slate-200 transition hover:text-rose-400"
            >
              <X className="h-5 w-5" />
            </button>
            {isImage ? (
              <div className="h-full overflow-auto rounded-2xl border border-white/10 bg-black/30 p-4">
                <img src={basePreviewUrl} alt={selectedDoc?.filename || "preview"} className="mx-auto max-h-full" />
              </div>
            ) : (
              <iframe src={basePreviewUrl} title="Preview" className="h-full w-full rounded-2xl bg-white" />
            )}
          </div>
        </div>
      )}

      <div className="space-y-3">
        <h1 className="text-4xl font-semibold leading-tight text-white sm:text-5xl">
          Поиск по базе знаний
        </h1>
        <p className="max-w-2xl text-lg text-slate-300">
          Найдите нужный документ по содержимому, названию файла, пути или якорям.
        </p>
      </div>

      <form
        onSubmit={onSearch}
        className="relative rounded-3xl border border-white/10 bg-panel p-4 shadow-glow sm:p-6"
        ref={suggestionsRef}
      >
        <div className="flex flex-col gap-3 sm:flex-row">
          <input
            type="text"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            onFocus={() => setShowSuggestions(suggestions.length > 0)}
            onKeyDown={onSearchKeyDown}
            placeholder="Введите слово"
            className="h-12 flex-1 rounded-2xl border border-white/10 bg-panelSoft px-4 text-slate-100 outline-none ring-0 placeholder:text-slate-400 focus:border-accent"
          />
          <button
            type="submit"
            className="btn-primary-gradient h-12 rounded-2xl px-6 font-medium"
          >
            Найти
          </button>
        </div>

        {showSuggestions && suggestions.length > 0 && (
          <div className="absolute left-4 right-4 top-[4.8rem] z-20 rounded-2xl border border-white/10 bg-slate-950/95 p-2 shadow-2xl sm:right-[10.5rem]">
            {suggestions.map((suggestion, index) => (
              <button
                key={`${suggestion.label}-${index}`}
                type="button"
                onClick={() => {
                  void handleSuggestionChoose(suggestion);
                }}
                className={`block w-full rounded-xl px-3 py-2 text-left text-sm transition ${
                  index === activeSuggestionIndex
                    ? "bg-white/10 text-white"
                    : "text-slate-300 hover:bg-white/5"
                }`}
              >
                {suggestion.label}
              </button>
            ))}
          </div>
        )}
      </form>

      <div className="grid gap-5 xl:grid-cols-[1.3fr_1fr]">
        <div className="space-y-4">
          {state === "loading" && (
            <div className="rounded-3xl border border-white/10 bg-panel p-5 text-slate-200">
              Идет поиск...
            </div>
          )}

          {state === "error" && (
            <div className="rounded-3xl border border-rose-300/25 bg-rose-500/10 p-5 text-rose-100">
              Ошибка поиска. Проверьте API и попробуйте снова.
            </div>
          )}

          {state === "done" && results.length === 0 && (
            <div className="rounded-3xl border border-white/10 bg-panel p-5 text-slate-300">
              Ничего не найдено.
            </div>
          )}

          {results.map((item) => {
            const isSelected = selectedId === item.doc_id;
            return (
              <article
                key={item.doc_id}
                role="button"
                tabIndex={0}
                onClick={() => {
                  void selectDocument(item.doc_id);
                }}
                onKeyDown={(event) => {
                  if (event.key === "Enter" || event.key === " ") {
                    void selectDocument(item.doc_id);
                  }
                }}
                className={`cursor-pointer rounded-3xl border p-5 transition ${
                  isSelected
                    ? "border-accent bg-teal-400/10 shadow-glow"
                    : "border-white/10 bg-panel hover:border-teal-200/40"
                }`}
              >
                <h2 className="text-lg font-semibold text-white">{item.filename}</h2>
                <p className="mt-1 text-sm text-slate-400">{item.path}</p>
                {Array.isArray(item.highlight) && item.highlight.length > 0 && (
                  <div className="mt-3 space-y-2">
                    {item.highlight.map((part, index) => (
                      <p
                        key={`${item.doc_id}-hl-${index}`}
                        className="rounded-xl bg-white/5 px-3 py-2 text-sm text-slate-200 [&_em]:rounded [&_em]:bg-yellow-300/30 [&_em]:px-1 [&_em]:not-italic"
                        dangerouslySetInnerHTML={{ __html: part }}
                      />
                    ))}
                  </div>
                )}
              </article>
            );
          })}
        </div>

        <aside className="h-fit rounded-3xl border border-white/10 bg-panel p-6">
          <h3 className="text-lg font-semibold text-white">Панель документа</h3>

          {!selectedId && (
            <div className="mt-4 space-y-2 text-sm text-slate-400">
              <p>Выберите результат слева для предпросмотра.</p>
              <p>Здесь можно просмотреть документ и скачать оригинал.</p>
            </div>
          )}

          {docLoading && <p className="mt-4 text-sm text-slate-300">Загрузка документа...</p>}

          {docError && (
            <p className="mt-4 rounded-xl border border-rose-300/25 bg-rose-500/10 p-3 text-sm text-rose-100">
              Не удалось загрузить данные документа.
            </p>
          )}

          {selectedDoc && (
            <div className="mt-4 space-y-4">
              <div className="space-y-2">
                <p className="text-xl font-semibold text-white">{selectedDoc.filename}</p>
                <p className="break-all text-sm text-slate-300">{selectedDoc.path}</p>
              </div>

              <div className="grid grid-cols-2 gap-3 text-sm">
                <div className="rounded-xl bg-white/5 p-3">
                  <p className="text-xs uppercase tracking-wide text-slate-400">Размер</p>
                  <p className="mt-1 text-slate-100">{formatSize(selectedDoc.size_bytes)}</p>
                </div>
                <div className="rounded-xl bg-white/5 p-3">
                  <p className="text-xs uppercase tracking-wide text-slate-400">Дата изменения</p>
                  <p className="mt-1 text-slate-100">{formatDate(selectedDoc.mtime)}</p>
                </div>
              </div>

              {downloadUrl && (
                <button
                  type="button"
                  onClick={() => {
                    void handleDownload();
                  }}
                  className="btn-primary-gradient inline-flex h-10 items-center rounded-xl px-4 text-sm font-medium"
                >
                  Скачать оригинал
                </button>
              )}

              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <h4 className="text-sm font-semibold uppercase tracking-wide text-slate-300">Предпросмотр</h4>
                  {(isPdf || isOfficeDoc || isImage) && basePreviewUrl && (
                    <button
                      type="button"
                      onClick={() => setPreviewOpen(true)}
                      className="rounded-xl border border-white/10 bg-white/5 px-3 py-2 text-xs uppercase tracking-wide text-slate-200 hover:bg-white/10"
                    >
                      Развернуть
                    </button>
                  )}
                </div>

                {previewLoading && (
                  <div className="rounded-2xl border border-white/10 bg-white/5 p-4 text-sm text-slate-300">
                    Готовлю предпросмотр...
                  </div>
                )}

                {basePreviewUrl && !previewBlocked && isImage && (
                  <div className="max-h-[520px] overflow-auto rounded-2xl border border-white/10 bg-black/30 p-2">
                    <img
                      src={basePreviewUrl}
                      alt={selectedDoc.filename}
                      className="h-auto w-full rounded-lg"
                      onLoad={() => setPreviewLoading(false)}
                      onError={() => {
                        setPreviewBlocked(true);
                        setPreviewLoading(false);
                        showToast("Сейчас невозможно открыть предпросмотр. Попробуйте позже.");
                      }}
                    />
                  </div>
                )}

                {inlinePreviewUrl && !previewBlocked && (isPdf || isOfficeDoc) && !isImage && (
                  <div className="overflow-hidden rounded-2xl border border-white/10">
                    <iframe
                      src={inlinePreviewUrl}
                      title="PDF Preview"
                      className="h-[520px] w-full bg-white"
                      onLoad={() => setPreviewLoading(false)}
                      onError={() => {
                        setPreviewBlocked(true);
                        setPreviewLoading(false);
                        showToast("Сейчас невозможно открыть предпросмотр. Попробуйте позже.");
                      }}
                    />
                  </div>
                )}

                {(!basePreviewUrl || previewBlocked || (!isPdf && !isOfficeDoc && !isImage)) && !previewLoading && (
                  <div className="rounded-2xl border border-white/10 bg-white/5 p-4 text-sm text-slate-300">
                    Предпросмотр для этого формата пока недоступен. Используйте скачивание.
                  </div>
                )}

                {selectedSearchResult?.score !== undefined && (
                  <p className="text-xs text-slate-500">
                    Релевантность: {selectedSearchResult.score.toFixed(2)}
                  </p>
                )}
              </div>

              <div className="space-y-2">
                <h4 className="text-sm font-semibold uppercase tracking-wide text-slate-300">Якоря</h4>
                {anchorsLoading && <p className="text-sm text-slate-400">Загрузка якорей...</p>}
                <div className="flex flex-wrap gap-2">
                  {anchors.map((anchor) => (
                    <button
                      key={anchor.anchor_id}
                      type="button"
                      onClick={() => {
                        void removeAnchor(anchor.anchor_id);
                      }}
                      className="rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-slate-200 hover:border-rose-300/40"
                    >
                      {anchor.name} x
                    </button>
                  ))}
                  {anchors.length === 0 && !anchorsLoading && (
                    <span className="text-xs text-slate-400">Нет якорей</span>
                  )}
                </div>
                <div className="space-y-2">
                  <div className="flex gap-2">
                    <input
                      type="text"
                      value={anchorInput}
                      onChange={(event) => setAnchorInput(event.target.value)}
                      placeholder="Добавить якорь..."
                      className="h-10 flex-1 rounded-xl border border-white/10 bg-panelSoft px-3 text-sm text-slate-100 placeholder:text-slate-400 focus:border-accent focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => void addAnchor()}
                      className="btn-primary-gradient h-10 rounded-xl px-4 text-sm font-medium"
                    >
                      Добавить
                    </button>
                  </div>
                  {anchorSuggestions.length > 0 && (
                    <div className="rounded-xl border border-white/10 bg-slate-950/70 p-2 text-sm text-slate-200">
                      {anchorSuggestions.map((suggestion) => (
                        <button
                          key={suggestion.anchor_id}
                          type="button"
                          onClick={() => setAnchorInput(suggestion.name)}
                          className="block w-full rounded-lg px-2 py-1 text-left hover:bg-white/10"
                        >
                          {suggestion.name}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}
        </aside>
      </div>
    </section>
  );
}
