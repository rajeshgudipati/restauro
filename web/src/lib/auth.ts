const ACCESS_KEY = "restauro_access";
const REFRESH_KEY = "restauro_refresh";

export interface TokenPayload {
  sub: string;
  user_id: number;
  name: string;
  role: string;
  exp: number;
  chain_id?: number;
  restaurant_id?: number;
}

export function getAccessToken(): string | null {
  return localStorage.getItem(ACCESS_KEY);
}

export function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_KEY);
}

export function storeTokens(access: string, refresh: string): void {
  localStorage.setItem(ACCESS_KEY, access);
  localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearTokens(): void {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

export function decodePayload(token: string): TokenPayload | null {
  try {
    const payload = token.split(".")[1];
    return JSON.parse(atob(payload)) as TokenPayload;
  } catch {
    return null;
  }
}

export function isExpired(token: string): boolean {
  const payload = decodePayload(token);
  if (!payload) return true;
  return Date.now() / 1000 > payload.exp - 30;
}
