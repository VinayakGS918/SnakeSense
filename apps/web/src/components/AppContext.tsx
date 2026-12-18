"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { clearAuth, createIncidentReport, getStoredUser } from "@/lib/api";
import { listQueuedIncidents, removeQueuedIncident } from "@/lib/offline_queue";
import type { Language, UserProfile } from "@/lib/types";

export type TextSize = "normal" | "large" | "xlarge";

interface AppContextValue {
  lang: Language;
  setLang: (lang: Language) => void;
  highContrast: boolean;
  setHighContrast: (v: boolean) => void;
  textSize: TextSize;
  setTextSize: (s: TextSize) => void;
  user: UserProfile | null;
  setUser: (u: UserProfile | null) => void;
  logout: () => void;
  isOnline: boolean;
  queuedCount: number;
  syncingQueue: boolean;
  refreshQueuedCount: () => Promise<void>;
  syncQueuedIncidentsNow: () => Promise<number>;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Language>("en");
  const [highContrast, setHighContrastState] = useState(false);
  const [textSize, setTextSizeState] = useState<TextSize>("normal");
  const [user, setUser] = useState<UserProfile | null>(null);
  const [isOnline, setIsOnline] = useState(true);
  const [queuedCount, setQueuedCount] = useState(0);
  const [syncingQueue, setSyncingQueue] = useState(false);

  const refreshQueuedCount = useCallback(async () => {
    const items = await listQueuedIncidents();
    setQueuedCount(items.length);
  }, []);

  const syncQueuedIncidentsNow = useCallback(async (): Promise<number> => {
    const items = await listQueuedIncidents();
    if (items.length === 0) {
      setQueuedCount(0);
      return 0;
    }
    setSyncingQueue(true);
    let synced = 0;
    try {
      for (const item of items) {
        try {
          await createIncidentReport(item.payload);
          await removeQueuedIncident(item.localId);
          synced += 1;
        } catch {
          // Stop on first failure so order is preserved while offline
          break;
        }
      }
      await refreshQueuedCount();
      return synced;
    } finally {
      setSyncingQueue(false);
    }
  }, [refreshQueuedCount]);

  useEffect(() => {
    const savedLang = localStorage.getItem("snakesense_lang") as Language | null;
    if (savedLang && ["en", "kn", "hi", "ta"].includes(savedLang)) {
      setLangState(savedLang);
    }
    const savedContrast = localStorage.getItem("snakesense_hc") === "1";
    setHighContrastState(savedContrast);
    const savedSize = localStorage.getItem("snakesense_text_size") as TextSize | null;
    if (savedSize && ["normal", "large", "xlarge"].includes(savedSize)) {
      setTextSizeState(savedSize);
    }
    setUser(getStoredUser());
    setIsOnline(navigator.onLine);
    refreshQueuedCount();
    if (navigator.onLine) {
      syncQueuedIncidentsNow();
    }

    const handleOnline = () => {
      setIsOnline(true);
      syncQueuedIncidentsNow();
    };
    const handleOffline = () => setIsOnline(false);
    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);

    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => undefined);
    }

    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
  }, [refreshQueuedCount, syncQueuedIncidentsNow]);

  const setLang = (next: Language) => {
    setLangState(next);
    localStorage.setItem("snakesense_lang", next);
  };

  const setHighContrast = (v: boolean) => {
    setHighContrastState(v);
    localStorage.setItem("snakesense_hc", v ? "1" : "0");
  };

  const setTextSize = (s: TextSize) => {
    setTextSizeState(s);
    localStorage.setItem("snakesense_text_size", s);
  };

  const logout = () => {
    clearAuth();
    setUser(null);
  };

  const sizeClass =
    textSize === "xlarge"
      ? "text-lg md:text-xl"
      : textSize === "large"
        ? "text-base md:text-lg"
        : "text-sm md:text-base";

  return (
    <AppContext.Provider
      value={{
        lang,
        setLang,
        highContrast,
        setHighContrast,
        textSize,
        setTextSize,
        user,
        setUser,
        logout,
        isOnline,
        queuedCount,
        syncingQueue,
        refreshQueuedCount,
        syncQueuedIncidentsNow,
      }}
    >
      <div
        className={`min-h-screen flex flex-col ${sizeClass} ${
          highContrast ? "bg-black text-yellow-200 hc-mode" : "bg-slate-50 text-slate-900"
        }`}
      >
        {children}
      </div>
    </AppContext.Provider>
  );
}

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
