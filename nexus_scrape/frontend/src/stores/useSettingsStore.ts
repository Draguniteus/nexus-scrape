import { create } from 'zustand';
import { persist } from 'zustand/middleware';

interface ApiKeyEntry {
  key: string;
  label: string;
  addedAt: string;
}

interface SettingsStore {
  apiKeys: Record<string, ApiKeyEntry>;
  darkMode: boolean;
  maxDepth: number;
  maxNodes: number;
  wsReconnect: boolean;
  riskThreshold: number;

  setApiKey: (name: string, key: string, label: string) => void;
  removeApiKey: (name: string) => void;
  getApiKey: (name: string) => string | undefined;
  setDarkMode: (v: boolean) => void;
  setMaxDepth: (v: number) => void;
  setMaxNodes: (v: number) => void;
  setWsReconnect: (v: boolean) => void;
  setRiskThreshold: (v: number) => void;
}

export const useSettingsStore = create<SettingsStore>()(
  persist(
    (set, get) => ({
      apiKeys: {},
      darkMode: true,
      maxDepth: 3,
      maxNodes: 500,
      wsReconnect: true,
      riskThreshold: 0,

      setApiKey: (name, key, label) =>
        set((s) => ({
          apiKeys: {
            ...s.apiKeys,
            [name]: { key, label, addedAt: new Date().toISOString() },
          },
        })),

      removeApiKey: (name) =>
        set((s) => {
          const { [name]: _, ...rest } = s.apiKeys;
          return { apiKeys: rest };
        }),

      getApiKey: (name) => get().apiKeys[name]?.key,

      setDarkMode: (v) => set({ darkMode: v }),
      setMaxDepth: (v) => set({ maxDepth: v }),
      setMaxNodes: (v) => set({ maxNodes: v }),
      setWsReconnect: (v) => set({ wsReconnect: v }),
      setRiskThreshold: (v) => set({ riskThreshold: v }),
    }),
    { name: 'nexus-settings' },
  ),
);
