/* Token storage — uses in-memory store for RN (replace with SecureStore in prod). */

let _access: string | null = null;
let _refresh: string | null = null;

export function getAccessToken(): string | null {
  return _access;
}

export function getRefreshToken(): string | null {
  return _refresh;
}

export function storeTokens(access: string, refresh: string): void {
  _access = access;
  _refresh = refresh;
}

export function clearTokens(): void {
  _access = null;
  _refresh = null;
}
