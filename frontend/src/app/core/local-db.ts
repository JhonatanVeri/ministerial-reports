/** Minimal IndexedDB key-value wrapper with a localStorage/in-memory fallback (tests, old browsers). */
const DB = 'ministerial-reports';
const STORES = ['drafts', 'uploads', 'cache'] as const;
export type Store = (typeof STORES)[number];

let opened: Promise<IDBDatabase> | null = null;
const memory: Record<string, Map<string, unknown>> = { drafts: new Map(), uploads: new Map(), cache: new Map() };

function open(): Promise<IDBDatabase> {
  opened ??= new Promise((resolve, reject) => {
    const request = indexedDB.open(DB, 2);
    request.onupgradeneeded = () =>
      STORES.forEach((s) => {
        if (!request.result.objectStoreNames.contains(s)) request.result.createObjectStore(s);
      });
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
  return opened;
}

const available = () => typeof indexedDB !== 'undefined';

async function run<T>(store: Store, mode: IDBTransactionMode, op: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const db = await open();
  return new Promise((resolve, reject) => {
    const request = op(db.transaction(store, mode).objectStore(store));
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

export const localDb = {
  async clear(store: Store): Promise<void> {
    if (!available()) {
      memory[store].clear();
      return;
    }
    await run(store, 'readwrite', (s) => s.clear());
  },
  async get<T>(store: Store, key: string): Promise<T | null> {
    if (!available()) return (memory[store].get(key) as T) ?? null;
    return ((await run<T | undefined>(store, 'readonly', (s) => s.get(key))) as T) ?? null;
  },
  async put(store: Store, key: string, value: unknown): Promise<void> {
    if (!available()) {
      memory[store].set(key, value);
      return;
    }
    await run(store, 'readwrite', (s) => s.put(value, key));
  },
  async delete(store: Store, key: string): Promise<void> {
    if (!available()) {
      memory[store].delete(key);
      return;
    }
    await run(store, 'readwrite', (s) => s.delete(key));
  },
  async entries<T>(store: Store): Promise<[string, T][]> {
    if (!available()) return [...memory[store].entries()] as [string, T][];
    const keys = await run<IDBValidKey[]>(store, 'readonly', (s) => s.getAllKeys());
    const values = await run<T[]>(store, 'readonly', (s) => s.getAll());
    return keys.map((k, i) => [String(k), values[i]]);
  },
};
