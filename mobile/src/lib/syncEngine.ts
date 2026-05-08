/**
 * Offline sync engine — pure TypeScript, no React Native dependencies.
 *
 * Design:
 *  - All POS actions write to the local queue first (offline-first).
 *  - pushOfflineQueue sends the pending batch to the server when online.
 *  - Dedup is server-side via device_id + local_order_id.
 *  - Conflict resolution: server wins (server_id is authoritative).
 *  - pullChanges fetches server deltas since the last sync timestamp.
 */

import type { OfflineOrder, SyncResult } from "../types";

export type PushFn = (
  orders: OfflineOrder[]
) => Promise<SyncResult>;

export type PullFn = (
  restaurantId: number,
  since: string
) => Promise<{ orders: { id: number; order_number: string; status: string; updated_at: string | null }[] }>;

/**
 * Push all pending orders to the server and mark them synced.
 * Returns the updated queue.
 */
export async function pushOfflineQueue(
  queue: OfflineOrder[],
  push: PushFn
): Promise<OfflineOrder[]> {
  const pending = queue.filter((o) => o.syncStatus === "pending");
  if (pending.length === 0) return queue;

  const result = await push(pending);
  const serverMap = new Map(
    result.synced.map((s) => [s.local_id, s.server_id])
  );

  return queue.map((o) => {
    const sid = serverMap.get(o.localId);
    if (sid !== undefined) {
      return { ...o, syncStatus: "synced" as const, serverId: sid };
    }
    return o;
  });
}

/**
 * Pull server-side changes since `since` and return the updated_at of
 * the latest record (for the next pull's `since` parameter).
 */
export async function pullChanges(
  restaurantId: number,
  since: string,
  pull: PullFn
): Promise<{ latestUpdatedAt: string; count: number }> {
  const data = await pull(restaurantId, since);
  const orders = data.orders ?? [];

  if (orders.length === 0) return { latestUpdatedAt: since, count: 0 };

  // Find the most recent updated_at
  const latest = orders
    .map((o) => o.updated_at ?? since)
    .reduce((max, ts) => (ts > max ? ts : max), since);

  return { latestUpdatedAt: latest, count: orders.length };
}

/**
 * Build a sync payload for the push endpoint from a queue entry.
 */
export function buildPushPayload(orders: OfflineOrder[]) {
  return {
    orders: orders.map((o) => ({
      device_id: o.deviceId,
      local_order_id: o.localId,
      restaurant_id: o.restaurantId,
      table_id: o.tableId,
      guest_count: o.guestCount,
      items: o.items.map((i) => ({
        menu_item_id: i.menuItemId,
        quantity: i.quantity,
      })),
    })),
  };
}

/**
 * Exponential backoff helper — returns next delay in ms (capped at maxMs).
 */
export function nextBackoff(currentMs: number, maxMs = 30_000): number {
  return Math.min(currentMs * 2, maxMs);
}
