import React, { useEffect, useState } from "react";
import {
  View, Text, TouchableOpacity, ScrollView,
  StyleSheet, ActivityIndicator, Alert,
} from "react-native";
import { api, sendToKitchen, createTerminalPaymentIntent } from "../lib/api";

interface MenuItem {
  id: number;
  name: string;
  price: number;
  category_name: string;
}

interface OrderItem {
  id: number;
  item_name: string;
  quantity: number;
  unit_price: number;
  status: string;
}

interface Order {
  id: number;
  order_number: string;
  status: string;
  subtotal: number;
  tax: number;
  total: number;
  payment_status: string;
  items: OrderItem[];
}

interface Props {
  orderId: number;
  restaurantId: number;
  onBack: () => void;
}

export default function OrderEntryScreen({ orderId, restaurantId, onBack }: Props) {
  const [order, setOrder] = useState<Order | null>(null);
  const [menuItems, setMenuItems] = useState<MenuItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [paying, setPaying] = useState(false);

  async function loadOrder() {
    const res = await api.get<Order>(`/api/orders/${orderId}`);
    setOrder(res.data);
  }

  async function loadMenu() {
    try {
      const res = await api.get<{ categories: { name: string; items: { id: number; name: string; price: number }[] }[] }>(
        `/api/menu/active?restaurant_id=${restaurantId}`
      );
      const flat: MenuItem[] = [];
      for (const cat of res.data.categories ?? []) {
        for (const item of cat.items ?? []) {
          flat.push({ ...item, category_name: cat.name });
        }
      }
      setMenuItems(flat);
    } catch { /* no active menu */ }
  }

  useEffect(() => {
    Promise.all([loadOrder(), loadMenu()]).finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [orderId]);

  async function addItem(menuItemId: number) {
    await api.post(`/api/orders/${orderId}/items`, {
      items: [{ menu_item_id: menuItemId, quantity: 1 }],
    });
    await loadOrder();
  }

  async function handleSendToKitchen() {
    await sendToKitchen(orderId);
    await loadOrder();
  }

  async function handleCardPayment() {
    setPaying(true);
    try {
      const intent = await createTerminalPaymentIntent(orderId);
      // In production: present intent.client_secret to Stripe Terminal SDK
      const res = await api.post<{ total: number }>(`/api/orders/${orderId}/payment/confirm`, {
        payment_intent_id: intent.payment_intent_id,
        payment_method: "card",
      });
      Alert.alert("Payment accepted", `Total: $${res.data.total.toFixed(2)}`);
      onBack();
    } catch {
      Alert.alert("Payment failed", "Please try again.");
    } finally {
      setPaying(false);
    }
  }

  if (loading || !order) {
    return (
      <View style={s.center}>
        <ActivityIndicator color="#6366f1" size="large" />
      </View>
    );
  }

  const activeItems = order.items.filter((i) => i.status !== "voided");
  const isPaid = order.payment_status === "paid";

  return (
    <View style={s.root}>
      <View style={s.header}>
        <TouchableOpacity onPress={onBack}>
          <Text style={s.back}>← Back</Text>
        </TouchableOpacity>
        <Text style={s.title}>{order.order_number}</Text>
      </View>

      <View style={s.body}>
        {/* Menu items */}
        <ScrollView style={s.menuCol}>
          <Text style={s.sectionLabel}>Add Items</Text>
          {Array.from(new Set(menuItems.map((m) => m.category_name))).map((cat) => (
            <View key={cat} style={s.catBlock}>
              <Text style={s.catName}>{cat}</Text>
              {menuItems.filter((m) => m.category_name === cat).map((item) => (
                <TouchableOpacity
                  key={item.id}
                  style={s.menuItem}
                  onPress={() => addItem(item.id)}
                  disabled={isPaid}
                >
                  <Text style={s.menuItemName}>{item.name}</Text>
                  <Text style={s.menuItemPrice}>${item.price.toFixed(2)}</Text>
                </TouchableOpacity>
              ))}
            </View>
          ))}
        </ScrollView>

        {/* Order summary */}
        <View style={s.orderCol}>
          <Text style={s.sectionLabel}>Order</Text>
          <ScrollView style={s.itemList}>
            {activeItems.map((item) => (
              <View key={item.id} style={s.orderItem}>
                <Text style={s.orderItemName}>
                  {item.quantity}× {item.item_name}
                </Text>
                <Text style={s.orderItemPrice}>
                  ${(item.quantity * item.unit_price).toFixed(2)}
                </Text>
              </View>
            ))}
          </ScrollView>

          <View style={s.totals}>
            <TotalRow label="Subtotal" value={`$${order.subtotal.toFixed(2)}`} />
            <TotalRow label="Tax" value={`$${order.tax.toFixed(2)}`} />
            <TotalRow label="Total" value={`$${order.total.toFixed(2)}`} bold />
          </View>

          {!isPaid && (
            <View style={s.actions}>
              {activeItems.some((i) => i.status === "pending") && (
                <TouchableOpacity style={s.kitchenBtn} onPress={handleSendToKitchen}>
                  <Text style={s.kitchenBtnText}>Send to Kitchen</Text>
                </TouchableOpacity>
              )}
              {order.total > 0 && (
                <TouchableOpacity
                  style={[s.payBtn, paying && s.btnDisabled]}
                  onPress={handleCardPayment}
                  disabled={paying}
                >
                  <Text style={s.payBtnText}>
                    {paying ? "Processing…" : "Pay by Card"}
                  </Text>
                </TouchableOpacity>
              )}
            </View>
          )}

          {isPaid && (
            <View style={s.paidBadge}>
              <Text style={s.paidText}>Paid</Text>
            </View>
          )}
        </View>
      </View>
    </View>
  );
}

function TotalRow({
  label, value, bold,
}: {
  label: string; value: string; bold?: boolean;
}) {
  return (
    <View style={s.totalRow}>
      <Text style={[s.totalLabel, bold && s.bold]}>{label}</Text>
      <Text style={[s.totalValue, bold && s.bold]}>{value}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: "#f8fafc" },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  header: {
    flexDirection: "row", alignItems: "center", gap: 16,
    paddingHorizontal: 16, paddingTop: 16, paddingBottom: 12,
    backgroundColor: "#fff", borderBottomWidth: 1, borderBottomColor: "#e2e8f0",
  },
  back: { color: "#6366f1", fontSize: 16, fontWeight: "700" },
  title: { color: "#0f172a", fontSize: 18, fontWeight: "900" },
  body: { flex: 1, flexDirection: "row" },
  menuCol: { flex: 1, borderRightWidth: 1, borderRightColor: "#e2e8f0" },
  orderCol: { width: 300, padding: 12 },
  sectionLabel: {
    color: "#94a3b8", fontSize: 10, fontWeight: "700",
    textTransform: "uppercase", letterSpacing: 1.5,
    paddingHorizontal: 12, paddingVertical: 8,
  },
  catBlock: { marginBottom: 8 },
  catName: {
    color: "#64748b", fontSize: 10, fontWeight: "700",
    textTransform: "uppercase", paddingHorizontal: 12, paddingVertical: 4,
  },
  menuItem: {
    flexDirection: "row", justifyContent: "space-between",
    paddingHorizontal: 12, paddingVertical: 10,
    backgroundColor: "#fff", borderBottomWidth: 1, borderBottomColor: "#f1f5f9",
  },
  menuItemName: { color: "#0f172a", fontSize: 14 },
  menuItemPrice: { color: "#475569", fontSize: 14, fontFamily: "monospace" },
  itemList: { flex: 1 },
  orderItem: {
    flexDirection: "row", justifyContent: "space-between",
    paddingVertical: 6, borderBottomWidth: 1, borderBottomColor: "#f1f5f9",
  },
  orderItemName: { color: "#0f172a", fontSize: 13, flex: 1 },
  orderItemPrice: { color: "#475569", fontSize: 13, fontFamily: "monospace" },
  totals: { borderTopWidth: 1, borderTopColor: "#e2e8f0", paddingTop: 8, marginTop: 8 },
  totalRow: {
    flexDirection: "row", justifyContent: "space-between", paddingVertical: 3,
  },
  totalLabel: { color: "#64748b", fontSize: 13 },
  totalValue: { color: "#0f172a", fontSize: 13, fontFamily: "monospace" },
  bold: { fontWeight: "700", color: "#0f172a", fontSize: 15 },
  actions: { gap: 8, marginTop: 12 },
  kitchenBtn: {
    backgroundColor: "#f59e0b", borderRadius: 12, paddingVertical: 12,
    alignItems: "center",
  },
  kitchenBtnText: { color: "#fff", fontWeight: "700", fontSize: 14 },
  payBtn: {
    backgroundColor: "#2563eb", borderRadius: 12, paddingVertical: 12,
    alignItems: "center",
  },
  payBtnText: { color: "#fff", fontWeight: "700", fontSize: 14 },
  btnDisabled: { opacity: 0.5 },
  paidBadge: {
    marginTop: 12, backgroundColor: "#f0fdf4", borderRadius: 12,
    borderWidth: 1, borderColor: "#86efac", paddingVertical: 12,
    alignItems: "center",
  },
  paidText: { color: "#16a34a", fontWeight: "700", fontSize: 14 },
});
