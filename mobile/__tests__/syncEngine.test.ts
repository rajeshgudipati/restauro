import {
  pushOfflineQueue,
  pullChanges,
  buildPushPayload,
  nextBackoff,
} from "../src/lib/syncEngine";
import type { OfflineOrder, SyncResult } from "../src/types";

function makeOrder(
  localId: string,
  status: OfflineOrder["syncStatus"] = "pending"
): OfflineOrder {
  return {
    localId,
    deviceId: "ipad-001",
    restaurantId: 1,
    tableId: 3,
    guestCount: 2,
    items: [{ menuItemId: 10, quantity: 1 }],
    createdAt: "2026-01-01T10:00:00.000Z",
    syncStatus: status,
  };
}

// ── pushOfflineQueue ──────────────────────────────────────────────────────────

test("pushes pending orders and marks them synced", async () => {
  const queue = [makeOrder("aaa"), makeOrder("bbb", "synced")];
  const mockPush = jest.fn<Promise<SyncResult>, [OfflineOrder[]]>().mockResolvedValue({
    synced: [{ local_id: "aaa", server_id: 42, created: true }],
    count: 1,
  });

  const result = await pushOfflineQueue(queue, mockPush);

  expect(mockPush).toHaveBeenCalledTimes(1);
  expect(mockPush).toHaveBeenCalledWith([queue[0]]);

  const aaa = result.find((o) => o.localId === "aaa")!;
  expect(aaa.syncStatus).toBe("synced");
  expect(aaa.serverId).toBe(42);

  // Already-synced order unchanged
  const bbb = result.find((o) => o.localId === "bbb")!;
  expect(bbb.syncStatus).toBe("synced");
  expect(bbb.serverId).toBeUndefined();
});

test("does not call push when queue is empty", async () => {
  const mockPush = jest.fn();
  const result = await pushOfflineQueue([], mockPush);
  expect(mockPush).not.toHaveBeenCalled();
  expect(result).toEqual([]);
});

test("does not call push when all orders already synced", async () => {
  const mockPush = jest.fn();
  const queue = [makeOrder("aaa", "synced"), makeOrder("bbb", "synced")];
  await pushOfflineQueue(queue, mockPush);
  expect(mockPush).not.toHaveBeenCalled();
});

test("leaves order as pending when server does not acknowledge it", async () => {
  const queue = [makeOrder("aaa")];
  const mockPush = jest.fn<Promise<SyncResult>, [OfflineOrder[]]>().mockResolvedValue({
    synced: [],
    count: 0,
  });

  const result = await pushOfflineQueue(queue, mockPush);
  expect(result[0].syncStatus).toBe("pending");
  expect(result[0].serverId).toBeUndefined();
});

test("pushes multiple pending orders in a single call", async () => {
  const queue = [makeOrder("a1"), makeOrder("a2"), makeOrder("a3")];
  const mockPush = jest.fn<Promise<SyncResult>, [OfflineOrder[]]>().mockResolvedValue({
    synced: [
      { local_id: "a1", server_id: 1, created: true },
      { local_id: "a2", server_id: 2, created: true },
      { local_id: "a3", server_id: 3, created: true },
    ],
    count: 3,
  });

  const result = await pushOfflineQueue(queue, mockPush);
  expect(mockPush).toHaveBeenCalledTimes(1);
  expect(result.every((o) => o.syncStatus === "synced")).toBe(true);
  expect(result.map((o) => o.serverId)).toEqual([1, 2, 3]);
});

// ── pullChanges ───────────────────────────────────────────────────────────────

test("returns since unchanged when no orders returned", async () => {
  const mockPull = jest.fn().mockResolvedValue({ orders: [] });
  const { latestUpdatedAt, count } = await pullChanges(1, "2026-01-01T00:00:00Z", mockPull);
  expect(latestUpdatedAt).toBe("2026-01-01T00:00:00Z");
  expect(count).toBe(0);
});

test("returns max updated_at from returned orders", async () => {
  const mockPull = jest.fn().mockResolvedValue({
    orders: [
      { id: 1, order_number: "ORD-0001", status: "closed", updated_at: "2026-03-01T10:00:00Z" },
      { id: 2, order_number: "ORD-0002", status: "in_prep", updated_at: "2026-03-01T12:00:00Z" },
      { id: 3, order_number: "ORD-0003", status: "placed", updated_at: "2026-03-01T11:00:00Z" },
    ],
  });

  const { latestUpdatedAt, count } = await pullChanges(1, "2026-01-01T00:00:00Z", mockPull);
  expect(latestUpdatedAt).toBe("2026-03-01T12:00:00Z");
  expect(count).toBe(3);
});

test("handles orders with null updated_at gracefully", async () => {
  const mockPull = jest.fn().mockResolvedValue({
    orders: [
      { id: 1, order_number: "ORD-0001", status: "placed", updated_at: null },
    ],
  });

  const since = "2026-01-01T00:00:00Z";
  const { latestUpdatedAt } = await pullChanges(1, since, mockPull);
  // Falls back to `since` when updated_at is null
  expect(latestUpdatedAt).toBe(since);
});

// ── buildPushPayload ──────────────────────────────────────────────────────────

test("buildPushPayload maps fields correctly", () => {
  const orders = [makeOrder("local-1"), makeOrder("local-2")];
  const payload = buildPushPayload(orders);

  expect(payload.orders).toHaveLength(2);
  const first = payload.orders[0];
  expect(first.device_id).toBe("ipad-001");
  expect(first.local_order_id).toBe("local-1");
  expect(first.restaurant_id).toBe(1);
  expect(first.table_id).toBe(3);
  expect(first.guest_count).toBe(2);
  expect(first.items[0].menu_item_id).toBe(10);
  expect(first.items[0].quantity).toBe(1);
});

// ── nextBackoff ───────────────────────────────────────────────────────────────

test("nextBackoff doubles delay", () => {
  expect(nextBackoff(1_000)).toBe(2_000);
  expect(nextBackoff(2_000)).toBe(4_000);
  expect(nextBackoff(4_000)).toBe(8_000);
});

test("nextBackoff caps at maxMs", () => {
  expect(nextBackoff(20_000, 30_000)).toBe(30_000);
  expect(nextBackoff(30_000, 30_000)).toBe(30_000);
  expect(nextBackoff(100_000, 30_000)).toBe(30_000);
});
