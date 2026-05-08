import axios from "axios";
import type { SyncResult, OfflineOrder } from "../types";
import { buildPushPayload } from "./syncEngine";

const BASE_URL =
  process.env.RESTAURO_API_URL ?? "http://localhost:18001";

export const api = axios.create({ baseURL: BASE_URL });

let _token: string | null = null;

export function setAuthToken(token: string | null) {
  _token = token;
}

api.interceptors.request.use((config) => {
  if (_token) config.headers.Authorization = `Bearer ${_token}`;
  return config;
});

// ── REST helpers ───────────────────────────────────────────────────────────

export async function login(email: string, password: string) {
  const res = await api.post<{
    access_token: string;
    refresh_token: string;
    role: string;
    name: string;
  }>("/api/auth/login", { email, password });
  return res.data;
}

export async function getFloorPlan(restaurantId: number) {
  const res = await api.get<{
    tables: { id: number; label: string; seats: number; status: string }[];
  }>(`/api/floor-plans/${restaurantId}`);
  return res.data;
}

export async function createOrder(
  restaurantId: number,
  tableId: number | null,
  guestCount: number,
  shiftId?: number
) {
  const res = await api.post<{ id: number; order_number: string }>(
    "/api/orders",
    { restaurant_id: restaurantId, table_id: tableId, guest_count: guestCount, shift_id: shiftId }
  );
  return res.data;
}

export async function addOrderItems(
  orderId: number,
  items: { menu_item_id: number; quantity: number }[]
) {
  const res = await api.post(`/api/orders/${orderId}/items`, { items });
  return res.data;
}

export async function sendToKitchen(orderId: number) {
  const res = await api.post(`/api/orders/${orderId}/send-to-kitchen`);
  return res.data;
}

export async function getTerminalConnectionToken() {
  const res = await api.post<{ secret: string; mock: boolean }>(
    "/api/stripe/terminal/connection-token"
  );
  return res.data;
}

export async function createTerminalPaymentIntent(orderId: number) {
  const res = await api.post<{
    payment_intent_id: string;
    client_secret: string;
    amount: number;
    mock: boolean;
  }>("/api/stripe/terminal/payment-intent", { order_id: orderId });
  return res.data;
}

// ── Sync helpers ──────────────────────────────────────────────────────────

export async function pushOrders(
  orders: OfflineOrder[]
): Promise<SyncResult> {
  const res = await api.post<SyncResult>(
    "/api/orders/sync/push",
    buildPushPayload(orders)
  );
  return res.data;
}

export async function pullOrders(restaurantId: number, since: string) {
  const res = await api.get<{
    orders: {
      id: number;
      order_number: string;
      status: string;
      updated_at: string | null;
    }[];
  }>(`/api/orders/sync?restaurant_id=${restaurantId}&since=${encodeURIComponent(since)}`);
  return res.data;
}
