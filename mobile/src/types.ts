export interface OfflineOrderItem {
  menuItemId: number;
  quantity: number;
}

export interface OfflineOrder {
  localId: string;        // UUID generated on device
  deviceId: string;       // stable device identifier
  restaurantId: number;
  tableId: number | null;
  guestCount: number;
  items: OfflineOrderItem[];
  createdAt: string;      // ISO timestamp
  syncStatus: "pending" | "synced" | "conflict";
  serverId?: number;      // set after successful sync
}

export interface SyncResult {
  synced: { local_id: string; server_id: number; created: boolean }[];
  count: number;
}

export interface KitchenTicket {
  order_id: number;
  order_number: string;
  table_label: string | null;
  sent_at: string;
  items: { id: number; item_name: string; quantity: number }[];
}

export interface ConnectivityStatus {
  online: boolean;
  lastSync: string | null;   // ISO timestamp
}
