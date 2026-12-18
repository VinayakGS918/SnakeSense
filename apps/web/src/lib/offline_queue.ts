import type { SymptomTimelineEntry } from "./types";

export interface QueuedIncidentPayload {
  localId: string;
  queuedAt: string;
  payload: {
    latitude: number;
    longitude: number;
    location_source: "gps" | "manual" | "district_fallback";
    location_label?: string;
    victim_age_band: string;
    reported_by_role?: string;
    symptoms: string[];
    symptom_timeline: SymptomTimelineEntry[];
    bite_time_minutes_ago?: number;
    notes?: string;
    callback_phone?: string;
    assigned_hospital_id?: string;
    send_pre_alert?: boolean;
    consent_given: boolean;
  };
}

const QUEUE_STORAGE_KEY = "snakesense_offline_incident_queue_v1";
const IDB_NAME = "snakesense_offline_db";
const IDB_STORE = "incident_queue";

function openDb(): Promise<IDBDatabase | null> {
  if (typeof window === "undefined" || !("indexedDB" in window)) {
    return Promise.resolve(null);
  }
  return new Promise((resolve) => {
    try {
      const req = window.indexedDB.open(IDB_NAME, 1);
      req.onupgradeneeded = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains(IDB_STORE)) {
          db.createObjectStore(IDB_STORE, { keyPath: "localId" });
        }
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => resolve(null);
    } catch {
      resolve(null);
    }
  });
}

function readLocalStorageQueue(): QueuedIncidentPayload[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = localStorage.getItem(QUEUE_STORAGE_KEY);
    return raw ? (JSON.parse(raw) as QueuedIncidentPayload[]) : [];
  } catch {
    return [];
  }
}

function writeLocalStorageQueue(items: QueuedIncidentPayload[]): void {
  if (typeof window === "undefined") return;
  try {
    localStorage.setItem(QUEUE_STORAGE_KEY, JSON.stringify(items));
  } catch {
    // ignore storage limits
  }
}

export async function enqueueOfflineIncident(
  payload: QueuedIncidentPayload["payload"]
): Promise<QueuedIncidentPayload> {
  const item: QueuedIncidentPayload = {
    localId: `offline-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    queuedAt: new Date().toISOString(),
    payload,
  };

  const current = readLocalStorageQueue();
  writeLocalStorageQueue([...current, item]);

  const db = await openDb();
  if (db) {
    await new Promise<void>((resolve) => {
      try {
        const tx = db.transaction(IDB_STORE, "readwrite");
        tx.objectStore(IDB_STORE).put(item);
        tx.oncomplete = () => resolve();
        tx.onerror = () => resolve();
      } catch {
        resolve();
      }
    });
  }
  return item;
}

export async function listQueuedIncidents(): Promise<QueuedIncidentPayload[]> {
  const db = await openDb();
  if (db) {
    const fromIdb = await new Promise<QueuedIncidentPayload[] | null>((resolve) => {
      try {
        const tx = db.transaction(IDB_STORE, "readonly");
        const req = tx.objectStore(IDB_STORE).getAll();
        req.onsuccess = () => resolve((req.result as QueuedIncidentPayload[]) || []);
        req.onerror = () => resolve(null);
      } catch {
        resolve(null);
      }
    });
    if (fromIdb && fromIdb.length > 0) return fromIdb;
  }
  return readLocalStorageQueue();
}

export async function removeQueuedIncident(localId: string): Promise<void> {
  const remaining = readLocalStorageQueue().filter((item) => item.localId !== localId);
  writeLocalStorageQueue(remaining);

  const db = await openDb();
  if (db) {
    await new Promise<void>((resolve) => {
      try {
        const tx = db.transaction(IDB_STORE, "readwrite");
        tx.objectStore(IDB_STORE).delete(localId);
        tx.oncomplete = () => resolve();
        tx.onerror = () => resolve();
      } catch {
        resolve();
      }
    });
  }
}
