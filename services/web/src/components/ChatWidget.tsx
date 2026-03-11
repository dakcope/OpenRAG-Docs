"use client";

import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import { Expand, Minimize2, Minus, X } from "lucide-react";

import Toast from "@/components/Toast";

type Message = {
  id: number;
  role: "user" | "assistant";
  text: string;
  citations?: {
    doc_id: string;
    filename: string;
    path: string;
    snippets: string[];
    score: number;
  }[];
};

const initialMessages: Message[] = [
  { id: 1, role: "assistant", text: "Здравствуйте. Я помогу с навигацией по базе знаний." }
];

export default function ChatWidget() {
  const apiBase = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";
  const [isOpen, setIsOpen] = useState(false);
  const [isExpanded, setIsExpanded] = useState(false);
  const [messages, setMessages] = useState<Message[]>(initialMessages);
  const [input, setInput] = useState("");
  const [toastMessage, setToastMessage] = useState<string | null>(null);
  const toastTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [scopeMode, setScopeMode] = useState<"all" | "doc">("all");
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);
  const [openSources, setOpenSources] = useState<Record<number, boolean>>({});
  const [expandedSnippets, setExpandedSnippets] = useState<Record<string, boolean>>({});

  useEffect(() => {
    const handler = (event: Event) => {
      const detail = (event as CustomEvent).detail;
      if (detail?.doc_id) {
        setSelectedDocId(detail.doc_id);
      }
    };
    window.addEventListener("document-selected", handler);
    return () => window.removeEventListener("document-selected", handler);
  }, []);

  const containerClass = useMemo(() => {
    if (isExpanded) {
      return "fixed inset-0 z-50 p-4 sm:p-6";
    }
    return "fixed bottom-24 right-4 z-50 w-[calc(100vw-2rem)] max-w-md";
  }, [isExpanded]);

  const panelClass = isExpanded
    ? "flex h-full w-full flex-col rounded-3xl border border-white/10 bg-slate-950/95 shadow-2xl"
    : "flex h-[28rem] flex-col rounded-3xl border border-white/10 bg-slate-950/95 shadow-2xl";

  const sendMessage = (event: FormEvent) => {
    event.preventDefault();
    const content = input.trim();
    if (!content) return;

    const userMessage: Message = {
      id: Date.now(),
      role: "user",
      text: content
    };
    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setIsLoading(true);

    fetch(`${apiBase}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: content,
        history: messages.map((message) => ({
          role: message.role,
          content: message.text
        })),
        scope: {
          doc_id: scopeMode === "doc" ? selectedDocId : null
        }
      })
    })
      .then(async (response) => {
        if (!response.ok) {
          throw new Error("chat unavailable");
        }
        const data = await response.json();
        const assistantMessage: Message = {
          id: Date.now() + 1,
          role: "assistant",
          text: data?.answer || "Скоро здесь будет ассистент...",
          citations: Array.isArray(data?.citations) ? data.citations : []
        };
        setMessages((prev) => [...prev, assistantMessage]);
        setOpenSources((prev) => ({ ...prev, [assistantMessage.id]: false }));
        setIsLoading(false);
      })
      .catch(() => {
        if (toastTimerRef.current) {
          clearTimeout(toastTimerRef.current);
        }
        setToastMessage("Ассистент временно недоступен");
        toastTimerRef.current = setTimeout(() => {
          setToastMessage(null);
          toastTimerRef.current = null;
        }, 5000);
        setIsLoading(false);
      });
  };

  return (
    <>
      <Toast message={toastMessage} />
      <button
        type="button"
        onClick={() => setIsOpen(true)}
        className="btn-primary-gradient fixed bottom-6 right-6 z-40 inline-flex h-12 items-center rounded-full px-5 text-sm font-semibold"
      >
        Помощник
      </button>

      {isOpen && (
        <div className={containerClass}>
          <div className={panelClass}>
            <header className="flex items-center justify-between border-b border-white/10 px-4 py-3">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-200">Помощник</h3>
              <div className="flex items-center gap-2 text-xs">
                <div className="inline-flex h-9 items-center rounded-full border border-white/15 bg-white/10 p-1">
                  <button
                    type="button"
                    onClick={() => setScopeMode("all")}
                    className={`h-full rounded-full px-3 text-sm leading-none whitespace-nowrap ${scopeMode === "all" ? "btn-primary-gradient" : "text-slate-200 hover:bg-white/10"}`}
                  >
                    По всей базе
                  </button>
                  <button
                    type="button"
                    onClick={() => setScopeMode("doc")}
                    className={`h-full rounded-full px-3 text-sm leading-none whitespace-nowrap ${scopeMode === "doc" ? "btn-primary-gradient" : "text-slate-200 hover:bg-white/10"}`}
                    disabled={!selectedDocId}
                  >
                    По документу
                  </button>
                </div>
                <button
                  type="button"
                  onClick={() => setIsExpanded((prev) => !prev)}
                  aria-label={isExpanded ? "Обычный размер" : "Развернуть"}
                  className="rounded-full border border-white/15 p-2 text-slate-200 transition hover:bg-white/10"
                >
                  {isExpanded ? <Minimize2 className="h-3.5 w-3.5" /> : <Expand className="h-3.5 w-3.5" />}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setIsExpanded(false);
                    setIsOpen(false);
                  }}
                  aria-label="Закрыть"
                  className="rounded-full border border-white/15 p-2 text-slate-200 transition hover:border-rose-400/60 hover:text-rose-400"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            </header>

            <div className="flex-1 space-y-4 overflow-y-auto px-4 py-4">
              {messages.map((message) => {
                const isAssistant = message.role === "assistant";
                const hasSources = isAssistant && message.citations && message.citations.length > 0;
                const sourcesOpen = openSources[message.id] ?? false;

                if (!isAssistant) {
                  return (
                    <div
                      key={message.id}
                      className="ml-auto max-w-[85%] rounded-2xl bg-accent px-3 py-2 text-sm text-slate-950"
                    >
                      <div className="whitespace-pre-line">{message.text}</div>
                    </div>
                  );
                }

                return (
                  <div key={message.id} className="space-y-3">
                    <div className="max-w-[90%] rounded-2xl bg-panelSoft px-3 py-2 text-sm text-slate-100">
                      <div className="whitespace-pre-line">{message.text}</div>
                    </div>

                    {hasSources && (
                      <div className="space-y-2 text-xs text-slate-200">
                        <button
                          type="button"
                          onClick={() =>
                            setOpenSources((prev) => ({ ...prev, [message.id]: !sourcesOpen }))
                          }
                          className="flex items-center gap-2 text-[11px] uppercase tracking-wide text-slate-300"
                        >
                          Источники
                          <span className="text-[10px]">{sourcesOpen ? "▲" : "▼"}</span>
                        </button>
                        {sourcesOpen &&
                          message.citations?.map((cite) => {
                            const key = `${message.id}:${cite.doc_id}`;
                            const isExpandedSnippet = expandedSnippets[key] ?? false;
                            const snippets = cite.snippets?.slice(0, 2) ?? [];
                            const canExpand =
                              snippets.length > 1 || snippets.some((snippet) => snippet.length > 160);
                            return (
                              <div key={cite.doc_id} className="rounded-xl border border-white/10 bg-white/5 p-2">
                                <div className="font-semibold">{cite.filename}</div>
                                <div className="text-[11px] text-slate-400">{cite.path}</div>
                                {snippets.map((snippet, index) => (
                                  <div
                                    key={`${cite.doc_id}-s-${index}`}
                                    className={`mt-1 text-[11px] text-slate-300 ${
                                      isExpandedSnippet ? "" : "line-clamp-2"
                                    }`}
                                  >
                                    {snippet}
                                  </div>
                                ))}
                                <div className="mt-2 flex flex-wrap gap-2">
                                  <button
                                    type="button"
                                    onClick={() => {
                                      window.dispatchEvent(
                                        new CustomEvent("chat-open-document", { detail: { doc_id: cite.doc_id } })
                                      );
                                    }}
                                    className="rounded-full border border-white/15 px-2 py-1 text-[11px] text-slate-200 hover:bg-white/10"
                                  >
                                    Открыть
                                  </button>
                                  {canExpand && (
                                    <button
                                      type="button"
                                      onClick={() =>
                                        setExpandedSnippets((prev) => ({ ...prev, [key]: !isExpandedSnippet }))
                                      }
                                      className="rounded-full border border-white/15 px-2 py-1 text-[11px] text-slate-200 hover:bg-white/10"
                                    >
                                      {isExpandedSnippet ? "Скрыть" : "Показать еще"}
                                    </button>
                                  )}
                                </div>
                              </div>
                            );
                          })}
                      </div>
                    )}
                  </div>
                );
              })}
              {isLoading && (
                <div className="max-w-[85%] rounded-2xl bg-panelSoft px-3 py-2 text-sm text-slate-200">
                  Ассистент печатает...
                </div>
              )}
            </div>

            <form onSubmit={sendMessage} className="border-t border-white/10 p-3">
              <div className="flex items-center gap-2">
                <input
                  type="text"
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  placeholder="Напишите сообщение..."
                  className="h-10 flex-1 rounded-xl border border-white/10 bg-panelSoft px-3 text-sm text-slate-100 placeholder:text-slate-400 focus:border-accent focus:outline-none"
                />
                <button
                  type="submit"
                  className="btn-primary-gradient h-10 rounded-xl px-4 text-sm font-medium"
                >
                  Отправить
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}

