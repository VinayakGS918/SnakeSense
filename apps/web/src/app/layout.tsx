import type { Metadata } from "next";
import { AppProvider } from "@/components/AppContext";
import { SiteHeader } from "@/components/SiteHeader";
import "./globals.css";

export const metadata: Metadata = {
  title: "SnakeSense | Snakebite Emergency Response & Hospital Coordination",
  description:
    "Report a snakebite, find the nearest suitable hospital with verified antivenom stock, and read clinician-reviewed WHO/MoHFW first-aid guidance.",
  manifest: "/manifest.json",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AppProvider>
          <SiteHeader />
          <main className="flex-1 w-full max-w-6xl mx-auto px-4 py-6">{children}</main>
          <footer className="border-t border-slate-200 py-4 px-4 text-center text-xs text-slate-600">
            SnakeSense informs and coordinates emergency response. It never prescribes antivenom or dosage instructions.
          </footer>
        </AppProvider>
      </body>
    </html>
  );
}
