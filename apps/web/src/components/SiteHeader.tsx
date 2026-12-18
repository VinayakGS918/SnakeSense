"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { PhoneCall, ShieldAlert, Contrast, Type, WifiOff } from "lucide-react";
import { useApp, type TextSize } from "@/components/AppContext";
import { SUPPORTED_LANGUAGES, UI_TEXT } from "@/i18n/translations";
import type { Language } from "@/lib/types";

export function SiteHeader() {
  const pathname = usePathname();
  const {
    lang,
    setLang,
    highContrast,
    setHighContrast,
    textSize,
    setTextSize,
    user,
    logout,
    isOnline,
    queuedCount,
    syncingQueue,
    syncQueuedIncidentsNow,
  } = useApp();
  const t = UI_TEXT[lang];
  const helpline = process.env.NEXT_PUBLIC_EMERGENCY_HELPLINE || "108";

  const cycleTextSize = () => {
    const order: TextSize[] = ["normal", "large", "xlarge"];
    const next = order[(order.indexOf(textSize) + 1) % order.length];
    setTextSize(next);
  };

  const navLinkClass = (href: string) =>
    `px-3 py-1.5 rounded-md font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-offset-2 ${
      pathname === href
        ? highContrast
          ? "bg-yellow-400 text-black"
          : "bg-red-700 text-white"
        : highContrast
          ? "text-yellow-200 hover:bg-yellow-900"
          : "text-slate-700 hover:bg-slate-200"
    }`;

  return (
    <header className={highContrast ? "bg-zinc-950 border-b-2 border-yellow-400" : "bg-white border-b border-slate-200 shadow-sm"}>
      {/* Non-negotiable emergency banner */}
      <div
        role="region"
        aria-label="Emergency safety notice"
        className="bg-red-700 text-white px-4 py-2 text-xs sm:text-sm flex flex-wrap items-center justify-between gap-2"
      >
        <div className="flex items-center gap-2 font-medium">
          <ShieldAlert className="w-4 h-4 shrink-0" aria-hidden="true" />
          <span>{t.safetyBanner}</span>
        </div>
        <a
          href={`tel:${helpline}`}
          className="inline-flex items-center gap-1.5 bg-white text-red-800 font-bold px-3 py-1 rounded-md hover:bg-red-50 focus:outline-none focus:ring-2 focus:ring-white shrink-0"
        >
          <PhoneCall className="w-4 h-4" aria-hidden="true" />
          <span>{t.call108}</span>
        </a>
      </div>

      {(!isOnline || queuedCount > 0) && (
        <div
          role="status"
          aria-live="polite"
          className="bg-amber-100 text-amber-950 border-b border-amber-300 px-4 py-2 text-xs sm:text-sm flex flex-wrap items-center justify-between gap-2 font-medium"
        >
          <div className="flex items-center gap-2">
            <WifiOff className="w-4 h-4 shrink-0" aria-hidden="true" />
            <span>
              {!isOnline
                ? t.offlineBanner
                : `${queuedCount} offline report(s) queued for hospital dispatch sync.`}
            </span>
          </div>
          {isOnline && queuedCount > 0 && (
            <button
              type="button"
              onClick={() => syncQueuedIncidentsNow()}
              disabled={syncingQueue}
              className="px-3 py-1.5 min-h-[40px] rounded-md bg-amber-900 text-white text-xs font-bold hover:bg-amber-800"
            >
              {syncingQueue ? "..." : t.syncNow} ({queuedCount})
            </button>
          )}
        </div>
      )}

      <div className="max-w-6xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link href="/" className="text-xl font-extrabold tracking-tight flex items-center gap-2">
            <span className="inline-block w-3 h-3 rounded-full bg-red-600" aria-hidden="true" />
            <span>{t.brand}</span>
          </Link>
        </div>

        <nav aria-label="Main navigation" className="flex flex-wrap items-center gap-1 sm:gap-2">
          <Link href="/" className={navLinkClass("/")}>{t.navEmergency}</Link>
          <Link href="/hospitals" className={navLinkClass("/hospitals")}>{t.navHospitals}</Link>
          <Link href="/first-aid" className={navLinkClass("/first-aid")}>{t.navFirstAid}</Link>
          <Link href="/asha" className={navLinkClass("/asha")}>{t.navAshaMode}</Link>
          <Link href="/community" className={navLinkClass("/community")}>{t.navCommunity}</Link>
          <Link href="/assistant" className={navLinkClass("/assistant")}>{t.navAssistant}</Link>
          <Link href="/risk-map" className={navLinkClass("/risk-map")}>{t.navRiskMap}</Link>
          <Link href="/identify" className={navLinkClass("/identify")}>{t.navIdentify}</Link>
          {(user?.role === "hospital_staff" || user?.role === "admin") && (
            <Link href="/hospital-portal" className={navLinkClass("/hospital-portal")}>{t.navHospitalPortal}</Link>
          )}
          {user?.role === "admin" && (
            <Link href="/admin" className={navLinkClass("/admin")}>{t.navAdmin}</Link>
          )}
        </nav>

        <div className="flex flex-wrap items-center gap-2">
          {/* Language selector (48px accessible height on mobile/desktop) */}
          <div role="group" aria-label="Language selection" className="inline-flex rounded-md border border-slate-300 overflow-hidden text-xs">
            {SUPPORTED_LANGUAGES.map((opt: { code: Language; label: string }) => (
              <button
                key={opt.code}
                type="button"
                onClick={() => setLang(opt.code)}
                aria-pressed={lang === opt.code}
                className={`px-2.5 min-h-[44px] font-semibold focus:outline-none focus:ring-2 focus:ring-red-600 ${
                  lang === opt.code
                    ? "bg-slate-900 text-white"
                    : highContrast
                      ? "bg-black text-yellow-200 hover:bg-zinc-800"
                      : "bg-white text-slate-700 hover:bg-slate-100"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={cycleTextSize}
            title={t.textSize}
            aria-label={`${t.textSize}: ${textSize}`}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-slate-300 text-xs font-medium hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-red-600"
          >
            <Type className="w-3.5 h-3.5" aria-hidden="true" />
            <span className="hidden sm:inline">{textSize === "normal" ? "A" : textSize === "large" ? "A+" : "A++"}</span>
          </button>

          <button
            type="button"
            onClick={() => setHighContrast(!highContrast)}
            aria-pressed={highContrast}
            title={t.highContrast}
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-slate-300 text-xs font-medium hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-red-600"
          >
            <Contrast className="w-3.5 h-3.5" aria-hidden="true" />
            <span className="hidden sm:inline">{t.highContrast}</span>
          </button>

          {user ? (
            <button
              type="button"
              onClick={logout}
              className="px-2.5 py-1 rounded-md border border-slate-300 text-xs font-semibold hover:bg-slate-100"
            >
              {t.navSignOut} ({user.role})
            </button>
          ) : (
            <Link
              href="/login"
              className="px-2.5 py-1 rounded-md border border-slate-300 text-xs font-semibold hover:bg-slate-100"
            >
              {t.navSignIn}
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
