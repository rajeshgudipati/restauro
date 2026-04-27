import axios, { type InternalAxiosRequestConfig } from "axios";
import { getAccessToken, getRefreshToken, storeTokens, clearTokens, isExpired } from "./auth";

const BASE_URL = import.meta.env.VITE_API_URL ?? "";

export const api = axios.create({ baseURL: BASE_URL });

let refreshPromise: Promise<string> | null = null;

async function refreshAccessToken(): Promise<string> {
  const refresh = getRefreshToken();
  if (!refresh) throw new Error("No refresh token");
  const resp = await axios.post<{ access_token: string; refresh_token: string }>(
    `${BASE_URL}/api/auth/refresh`,
    { refresh_token: refresh },
  );
  storeTokens(resp.data.access_token, resp.data.refresh_token);
  return resp.data.access_token;
}

api.interceptors.request.use(async (config: InternalAxiosRequestConfig) => {
  let token = getAccessToken();
  if (!token) return config;

  if (isExpired(token)) {
    if (!refreshPromise) {
      refreshPromise = refreshAccessToken().finally(() => {
        refreshPromise = null;
      });
    }
    try {
      token = await refreshPromise;
    } catch {
      clearTokens();
      window.location.href = "/login";
      return config;
    }
  }

  config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err.response?.status === 401) {
      clearTokens();
      window.location.href = "/login";
    }
    return Promise.reject(err);
  },
);
