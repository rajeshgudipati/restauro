import {
  createContext,
  useContext,
  useState,
  useEffect,
  type ReactNode,
} from "react";
import { api } from "../lib/api";
import {
  storeTokens,
  clearTokens,
  getAccessToken,
  decodePayload,
} from "../lib/auth";
import type { UserInfo, LoginResponse } from "../types/api";

interface AuthState {
  user: UserInfo | null;
  isLoading: boolean;
}

interface AuthContextValue extends AuthState {
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ user: null, isLoading: true });

  useEffect(() => {
    const token = getAccessToken();
    if (token) {
      const payload = decodePayload(token);
      if (payload) {
        setState({
          user: {
            user_id: payload.user_id,
            login: payload.sub,
            name: payload.name,
            role: payload.role,
            chain_id: payload.chain_id,
            restaurant_id: payload.restaurant_id,
          },
          isLoading: false,
        });
        return;
      }
    }
    setState({ user: null, isLoading: false });
  }, []);

  async function login(email: string, password: string) {
    const resp = await api.post<LoginResponse>("/api/auth/login", {
      login: email,
      password,
    });
    storeTokens(resp.data.access_token, resp.data.refresh_token);
    const payload = decodePayload(resp.data.access_token);
    if (!payload) throw new Error("Invalid token received");
    if (resp.data.restaurant_id) {
      localStorage.setItem("restauro_restaurant_id", String(resp.data.restaurant_id));
    }
    setState({
      user: {
        user_id: payload.user_id,
        login: payload.sub,
        name: payload.name,
        role: payload.role,
        chain_id: payload.chain_id,
        restaurant_id: payload.restaurant_id,
      },
      isLoading: false,
    });
  }

  function logout() {
    clearTokens();
    setState({ user: null, isLoading: false });
  }

  return (
    <AuthContext.Provider value={{ ...state, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
