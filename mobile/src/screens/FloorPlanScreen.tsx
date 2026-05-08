import React, { useEffect, useState } from "react";
import {
  View, Text, TouchableOpacity, ScrollView,
  StyleSheet, ActivityIndicator,
} from "react-native";
import { getFloorPlan, createOrder } from "../lib/api";
import { useOrderStore } from "../store/useOrderStore";

interface Table {
  id: number;
  label: string;
  seats: number;
  status: string;
  current_order_id: number | null;
}

interface Props {
  restaurantId: number;
  onTableSelect: (tableId: number, orderId: number | null) => void;
}

const STATUS_COLORS: Record<string, string> = {
  open: "#16a34a",
  seated: "#6366f1",
  ordered: "#f59e0b",
  dirty: "#94a3b8",
};

export default function FloorPlanScreen({ restaurantId, onTableSelect }: Props) {
  const [tables, setTables] = useState<Table[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<number | null>(null);
  const { addOfflineOrder, sync } = useOrderStore();

  useEffect(() => {
    getFloorPlan(restaurantId)
      .then((data) => setTables(data.tables as Table[]))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [restaurantId]);

  async function openTable(table: Table) {
    if (table.current_order_id) {
      onTableSelect(table.id, table.current_order_id);
      return;
    }
    setBusy(table.id);
    try {
      const res = await createOrder(restaurantId, table.id, 2);
      onTableSelect(table.id, res.id);
    } catch {
      // Offline: queue locally
      const localId = addOfflineOrder(table.id, 2, []);
      void localId;
      sync().catch(() => {});
    } finally {
      setBusy(null);
    }
  }

  if (loading) {
    return (
      <View style={s.center}>
        <ActivityIndicator color="#6366f1" size="large" />
      </View>
    );
  }

  return (
    <View style={s.root}>
      <View style={s.header}>
        <Text style={s.title}>Floor Plan</Text>
      </View>
      <ScrollView contentContainerStyle={s.grid}>
        {tables.map((table) => {
          const color = STATUS_COLORS[table.status] ?? "#475569";
          return (
            <TouchableOpacity
              key={table.id}
              style={[s.table, { borderColor: color }]}
              onPress={() => openTable(table)}
              disabled={busy === table.id}
            >
              {busy === table.id ? (
                <ActivityIndicator color={color} />
              ) : (
                <>
                  <Text style={[s.tableLabel, { color }]}>{table.label}</Text>
                  <Text style={s.tableSeats}>{table.seats} seats</Text>
                  <View style={[s.statusDot, { backgroundColor: color }]} />
                </>
              )}
            </TouchableOpacity>
          );
        })}
        {tables.length === 0 && (
          <Text style={s.empty}>No tables configured.</Text>
        )}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: "#0f172a" },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  header: {
    paddingHorizontal: 20, paddingTop: 16, paddingBottom: 12,
    borderBottomWidth: 1, borderBottomColor: "#1e293b",
  },
  title: { color: "#fff", fontSize: 20, fontWeight: "900" },
  grid: { padding: 16, flexDirection: "row", flexWrap: "wrap", gap: 12 },
  table: {
    width: 120, height: 100, borderRadius: 14, borderWidth: 2,
    backgroundColor: "#1e293b", alignItems: "center", justifyContent: "center",
    gap: 4,
  },
  tableLabel: { fontSize: 20, fontWeight: "900" },
  tableSeats: { color: "#94a3b8", fontSize: 11 },
  statusDot: { width: 8, height: 8, borderRadius: 4 },
  empty: { color: "#475569", fontSize: 14, padding: 20 },
});
