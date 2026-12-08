import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { AuthUser, SystemRole } from '../types';
import { fetchCurrentUser, loginUser, registerUser } from '../services/api';

const TOKEN_STORAGE_KEY = 'mplad_ai_token';
const DEMO_USER_STORAGE_KEY = 'mplad_ai_demo_user';
const LOGGED_OUT_FLAG_KEY = 'mplad_ai_logged_out';

const DEMO_USERS: Record<SystemRole, AuthUser> = {
  MOSPI_ADMIN: {
    id: 'demo-mospi-admin',
    email: 'admin@mospi.gov.in',
    full_name: 'MoSPI National Administrator',
    role: 'MOSPI_ADMIN',
    is_active: true,
    created_at: '2026-01-01T00:00:00Z',
  },
  DISTRICT_COLLECTOR: {
    id: 'demo-collector-vns',
    email: 'collector.varanasi@gov.in',
    full_name: 'District Magistrate, Varanasi',
    role: 'DISTRICT_COLLECTOR',
    is_active: true,
    created_at: '2026-01-01T00:00:00Z',
  },
  MP: {
    id: 'demo-mp-vns',
    email: 'mp.varanasi@sansad.nic.in',
    full_name: 'Member of Parliament (UP-77)',
    role: 'MP',
    is_active: true,
    created_at: '2026-01-01T00:00:00Z',
  },
  AUDITOR: {
    id: 'demo-auditor-cag',
    email: 'auditor.diid@mospi.gov.in',
    full_name: 'Senior Vigilance Auditor',
    role: 'AUDITOR',
    is_active: true,
    created_at: '2026-01-01T00:00:00Z',
  },
  IMPLEMENTING_AGENCY: {
    id: 'demo-agency-pwd',
    email: 'exec.eng@upjalnigam.gov.in',
    full_name: 'Executive Engineer (Jal Nigam)',
    role: 'IMPLEMENTING_AGENCY',
    is_active: true,
    created_at: '2026-01-01T00:00:00Z',
  },
  CITIZEN: {
    id: 'demo-citizen',
    email: 'citizen@mplads.gov.in',
    full_name: 'Public Citizen Viewer',
    role: 'CITIZEN',
    is_active: true,
    created_at: '2026-01-01T00:00:00Z',
  },
};

interface AuthContextValue {
  user: AuthUser | null;
  token: string | null;
  isAuthenticated: boolean;
  isDemoMode: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<{ ok: boolean; error?: string }>;
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    role: SystemRole;
  }) => Promise<{ ok: boolean; error?: string }>;
  loginAsDemoRole: (role: SystemRole) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isDemoMode, setIsDemoMode] = useState<boolean>(false);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  useEffect(() => {
    const initAuth = async () => {
      const savedToken = localStorage.getItem(TOKEN_STORAGE_KEY);
      if (savedToken) {
        const profile = await fetchCurrentUser(savedToken);
        if (profile) {
          setToken(savedToken);
          setUser(profile);
          setIsDemoMode(false);
          setIsLoading(false);
          return;
        }
        localStorage.removeItem(TOKEN_STORAGE_KEY);
      }

      const savedDemo = localStorage.getItem(DEMO_USER_STORAGE_KEY);
      if (savedDemo) {
        try {
          const parsed = JSON.parse(savedDemo) as AuthUser;
          setUser(parsed);
          setIsDemoMode(true);
          setIsLoading(false);
          return;
        } catch {
          localStorage.removeItem(DEMO_USER_STORAGE_KEY);
        }
      }

      if (sessionStorage.getItem(LOGGED_OUT_FLAG_KEY) === 'true') {
        setIsLoading(false);
        return;
      }

      // Default to District Collector demo profile so Executive Dashboard works out-of-the-box
      const defaultDemo = DEMO_USERS.DISTRICT_COLLECTOR;
      setUser(defaultDemo);
      setIsDemoMode(true);
      setIsLoading(false);
    };

    initAuth();
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const res = await loginUser(email, password);
    if (!res) {
      return {
        ok: false,
        error: 'Invalid credentials or backend gateway unavailable. You can use Demo Role Sign-In below.',
      };
    }
    sessionStorage.removeItem(LOGGED_OUT_FLAG_KEY);
    localStorage.setItem(TOKEN_STORAGE_KEY, res.access_token);
    localStorage.removeItem(DEMO_USER_STORAGE_KEY);
    setToken(res.access_token);
    setUser(res.user);
    setIsDemoMode(false);
    return { ok: true };
  }, []);

  const register = useCallback(
    async (payload: { email: string; password: string; full_name: string; role: SystemRole }) => {
      const res = await registerUser(payload);
      if (!res) {
        return {
          ok: false,
          error: 'Registration failed. Ensure the FastAPI backend is running and email is unique.',
        };
      }
      sessionStorage.removeItem(LOGGED_OUT_FLAG_KEY);
      localStorage.setItem(TOKEN_STORAGE_KEY, res.access_token);
      localStorage.removeItem(DEMO_USER_STORAGE_KEY);
      setToken(res.access_token);
      setUser(res.user);
      setIsDemoMode(false);
      return { ok: true };
    },
    []
  );

  const loginAsDemoRole = useCallback((role: SystemRole) => {
    const demoUser = DEMO_USERS[role];
    sessionStorage.removeItem(LOGGED_OUT_FLAG_KEY);
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    localStorage.setItem(DEMO_USER_STORAGE_KEY, JSON.stringify(demoUser));
    setToken(null);
    setUser(demoUser);
    setIsDemoMode(true);
  }, []);

  const logout = useCallback(() => {
    sessionStorage.setItem(LOGGED_OUT_FLAG_KEY, 'true');
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    localStorage.removeItem(DEMO_USER_STORAGE_KEY);
    setToken(null);
    setUser(null);
    setIsDemoMode(false);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isAuthenticated: Boolean(user),
        isDemoMode,
        isLoading,
        login,
        register,
        loginAsDemoRole,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return ctx;
}
