"use client";

type ToastProps = {
  message: string | null;
};

export default function Toast({ message }: ToastProps) {
  if (!message) {
    return null;
  }

  return (
    <div className="pointer-events-none fixed right-6 top-6 z-[70] max-w-sm rounded-2xl border border-rose-300/30 bg-rose-500/20 px-4 py-3 text-sm text-rose-50 shadow-2xl backdrop-blur">
      {message}
    </div>
  );
}
