import { create } from "zustand";
import type { OfflineOrder, OfflineOrderItem, KitchenTicket } from "../types";
import { pushOfflineQueue, pullChanges, nextBackoff } from "../lib/syncEngine";
import { pushOrders, pullOrders } from "../lib/api";

interface OrderStore {
  queue: OfflineOrder[];
  deviceId: string;
  restaurantId: number;
  lastSyncAt: string;
  syncRunning: boolean;
  retryDelay: number;

  // KDS state
  tickets: KitchenTicket[];

  setRestaurantId: (id: number) => void;
  addOfflineOrder: (
    tableId: number | null,
    guestCount: number,
    items: OfflineOrderItem[]
  ) => string;
  sync: () => Promise<void>;
  addKitchenTicket: (ticket: KitchenTicket) => void;
  removeTicket: (orderId: number) => void;
}

function generateId(): string {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 9)}`;
}

export const useOrderStore = create<OrderStore>((set, get) => ({
  queue: [],
  deviceId: generateId(),
  restaurantId: 1,
  lastSyncAt: new Date(0).toISOString(),
  syncRunning: false,
  retryDelay: 1_000,
  tickets: [],

  setRestaurantId: (id) => set({ restaurantId: id }),

  addOfflineOrder: (tableId, guestCount, items) => {
    const localId = generateId();
    const order: OfflineOrder = {
      localId,
      deviceId: get().deviceId,
      restaurantId: get().restaurantId,
      tableId,
      guestCount,
      items,
      createdAt: new Date().toISOString(),
      syncStatus: "pending",
    };
    set((s) => ({ queue: [...s.queue, order] }));
    return localId;
  },

  sync: async () => {
    if (get().syncRunning) return;
    set({ syncRunning: true });
    try {
      // Push pending orders
      const updatedQueue = await pushOfflineQueue(get().queue, pushOrders);
      // Pull server changes
      const { latestUpdatedAt } = await pullChanges(
        get().restaurantId,
        get().lastSyncAt,
        pullOrders
      );
      set({
        queue: updatedQueue,
        lastSyncAt: latestUpdatedAt,
        retryDelay: 1_000,
      });
    } catch {
      const delay = nextBackoff(get().retryDelay);
      set({ retryDelay: delay });
      setTimeout(() => get().sync(), delay);
    } finally {
      set({ syncRunning: false });
    }
  },

  addKitchenTicket: (ticket) =>
    set((s) => {
      const exists = s.tickets.find((t) => t.order_id === ticket.order_id);
      if (exists) return s;
      return { tickets: [...s.tickets, ticket] };
    }),

  removeTicket: (orderId) =>
    set((s) => ({ tickets: s.tickets.filter((t) => t.order_id !== orderId) })),
}));
