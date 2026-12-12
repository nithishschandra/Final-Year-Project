import { create } from 'zustand';
import { cognivizApi } from '../services/cognivizService';
import type { UserPreferences, UserSummary, Workspace } from '../types';

const safeStorage = {
  get: (key: string): string | null =>
    typeof window !== 'undefined' && typeof window.localStorage?.getItem === 'function'
      ? window.localStorage.getItem(key)
      : null,
  set: (key: string, val: string): void => {
    if (typeof window !== 'undefined' && typeof window.localStorage?.setItem === 'function') {
      window.localStorage.setItem(key, val);
    }
  },
  remove: (key: string): void => {
    if (typeof window !== 'undefined' && typeof window.localStorage?.removeItem === 'function') {
      window.localStorage.removeItem(key);
    }
  },
};

interface AuthState {
  token: string | null;
  user: UserSummary | null;
  workspaces: Workspace[];
  activeWorkspaceId: string | null;
  preferences: UserPreferences | null;
  initializing: boolean;
  setSession: (token: string, user: UserSummary, workspaceId: string) => Promise<void>;
  initialize: () => Promise<void>;
  setActiveWorkspace: (workspaceId: string) => void;
  refreshWorkspaces: () => Promise<void>;
  refreshUser: () => Promise<void>;
  refreshPreferences: () => Promise<void>;
  logout: () => Promise<void>;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  token: safeStorage.get('cogniviz_token'),
  user: null,
  workspaces: [],
  activeWorkspaceId: safeStorage.get('cogniviz_workspace_id'),
  preferences: null,
  initializing: true,

  setSession: async (token, user, workspaceId) => {
    safeStorage.set('cogniviz_token', token);
    safeStorage.set('cogniviz_workspace_id', workspaceId);
    set({ token, user, activeWorkspaceId: workspaceId, initializing: false });
    await Promise.allSettled([get().refreshWorkspaces(), get().refreshPreferences()]);
  },

  initialize: async () => {
    const token = safeStorage.get('cogniviz_token');
    if (!token) {
      set({ token: null, user: null, initializing: false });
      return;
    }
    try {
      const [user, workspaces, preferences] = await Promise.all([
        cognivizApi.getMe(),
        cognivizApi.listWorkspaces(),
        cognivizApi.getPreferences(),
      ]);
      const savedWs = safeStorage.get('cogniviz_workspace_id');
      const validWs =
        workspaces.find((w) => w.id === savedWs)?.id ?? workspaces[0]?.id ?? null;
      if (validWs) {
        safeStorage.set('cogniviz_workspace_id', validWs);
      }
      set({
        token,
        user,
        workspaces,
        activeWorkspaceId: validWs,
        preferences,
        initializing: false,
      });
    } catch {
      safeStorage.remove('cogniviz_token');
      set({ token: null, user: null, workspaces: [], initializing: false });
    }
  },

  setActiveWorkspace: (workspaceId) => {
    safeStorage.set('cogniviz_workspace_id', workspaceId);
    set({ activeWorkspaceId: workspaceId });
  },

  refreshWorkspaces: async () => {
    const workspaces = await cognivizApi.listWorkspaces();
    const current = get().activeWorkspaceId;
    const valid = workspaces.find((w) => w.id === current)?.id ?? workspaces[0]?.id ?? null;
    if (valid) safeStorage.set('cogniviz_workspace_id', valid);
    set({ workspaces, activeWorkspaceId: valid });
  },

  refreshUser: async () => {
    const user = await cognivizApi.getMe();
    set({ user });
  },

  refreshPreferences: async () => {
    const preferences = await cognivizApi.getPreferences();
    set({ preferences });
  },

  logout: async () => {
    try {
      await cognivizApi.logout();
    } catch {
      // ignore if token already expired
    }
    safeStorage.remove('cogniviz_token');
    safeStorage.remove('cogniviz_workspace_id');
    set({
      token: null,
      user: null,
      workspaces: [],
      activeWorkspaceId: null,
      preferences: null,
    });
  },
}));
