import "./globals.css";
import type { Metadata } from "next";

import ChatWidget from "@/components/ChatWidget";
import Navbar from "@/components/Navbar";
import ServiceStatus from "@/components/ServiceStatus";

export const metadata: Metadata = {
  title: "База знаний",
  description: "Интерфейс поиска по документам базы знаний"
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru">
      <body className="min-h-screen bg-canvas text-slate-100 antialiased">
        <div className="pointer-events-none fixed inset-0 bg-[radial-gradient(circle_at_20%_10%,rgba(78,205,196,0.15),transparent_35%),radial-gradient(circle_at_85%_20%,rgba(44,149,212,0.16),transparent_30%),linear-gradient(180deg,#080b17_0%,#090f1f_55%,#0a1224_100%)]" />
        <div className="relative z-10 mx-auto min-h-screen max-w-6xl px-4 pb-10 pt-14 sm:px-8">
          <Navbar />
          <main>{children}</main>
        </div>
        <ServiceStatus />
        <ChatWidget />
      </body>
    </html>
  );
}
