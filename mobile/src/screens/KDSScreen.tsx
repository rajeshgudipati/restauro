import React, { useCallback, useEffect, useRef, useState } from "react";
import {
  View, Text, TouchableOpacity, ScrollView,
  StyleSheet, StatusBar,
} from "react-native";
import { api } from "../lib/api";
import type { KitchenTicket } from "../types";

const BASE_URL = process.env.RESTAURO_API_URL ?? "http://localhost:18001";

interface Props {
  restaurantId: number;
  token: string;
}

type WsState = "connecting" | "connected" | "disconnected";

function ageMs(isoStr: string | null): number {
  if (!isoStr) return 0;
  return Math.max(0, Date.now() - new Date(isoStr).getTime());
}

function formatElapsed(ms: number): string {
  const s = Math.floor(ms / 1000);
  return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${s % 60}s`;
}

export default function KDSScreen({ restaurantId, token }: Props) {
  const [tickets, setTickets] = useState<KitchenTicket[]>([]);
  const [wsState, setWsState] = useState<WsState>("disconnected");
  const [, setTick] = useState(0);
  const wsRef = useRef<WebSocket | null>(null);
  const retryDelay = useRef(1_000);
  const unmounted = useRef(false);

  async function loadTickets() {
    try {
      const res = await api.get<{ orders: KitchenTicket[] }>(
        `/api/orders?restaurant_id=${restaurantId}&status=in_prep`
      );
      setTickets(res.data.orders ?? []);
    } catch { /* ignore */ }
  }

  const connect = useCallback(() => {
    if (unmounted.current) return;
    const proto = BASE_URL.startsWith("https") ? "wss" : "ws";
    const host = BASE_URL.replace(/^https?:\/\//, "");
    const ws = new WebSocket(`${proto}://${host}/ws/${restaurantId}?token=${token}`);
    wsRef.current = ws;
    setWsState("connecting");

    ws.onopen = () => {
      if (unmounted.current) { ws.close(); return; }
      setWsState("connected");
      retryDelay.current = 1_000;
    };

    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data as string) as { type: string };
        if (msg.type === "kitchen_ticket") {
          const t = msg as unknown as KitchenTicket & { type: string };
          setTickets((prev) => {
            if (prev.find((x) => x.order_id === t.order_id)) return prev;
            return [...prev, t];
          });
        } else if (msg.type === "order_updated") {
          const u = msg as { order_id: number; status: string };
          if (["ready", "closed", "served"].includes(u.status)) {
            setTickets((prev) => prev.filter((x) => x.order_id !== u.order_id));
          }
        }
      } catch { /* bad frame */ }
    };

    ws.onclose = () => {
      if (unmounted.current) return;
      setWsState("disconnected");
      wsRef.current = null;
      const delay = Math.min(retryDelay.current, 30_000);
      retryDelay.current = delay * 2;
      setTimeout(connect, delay);
    };

    ws.onerror = () => ws.close();
  }, [restaurantId, token]);

  useEffect(() => {
    unmounted.current = false;
    loadTickets();
    connect();
    const ticker = setInterval(() => setTick((t) => t + 1), 1_000);
    return () => {
      unmounted.current = true;
      clearInterval(ticker);
      if (wsRef.current) {
        wsRef.current.onclose = null;
        wsRef.current.close();
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [restaurantId]);

  async function markReady(orderId: number) {
    await api.patch(`/api/orders/${orderId}`, { status: "ready" });
    setTickets((prev) => prev.filter((t) => t.order_id !== orderId));
  }

  const wsDotColor =
    wsState === "connected" ? "#22c55e"
    : wsState === "connecting" ? "#f59e0b"
    : "#ef4444";

  return (
    <View style={s.root}>
      <StatusBar barStyle="light-content" backgroundColor="#0f172a" />
      <View style={s.header}>
        <Text style={s.title}>Kitchen Display</Text>
        <View style={[s.dot, { backgroundColor: wsDotColor }]} />
      </View>

      <ScrollView contentContainerStyle={s.grid}>
        {tickets.length === 0 ? (
          <View style={s.empty}>
            <Text style={s.emptyIcon}>✓</Text>
            <Text style={s.emptyTitle}>All caught up</Text>
            <Text style={s.emptySub}>No orders in prep</Text>
          </View>
        ) : (
          tickets.map((ticket) => {
            const ms = ageMs(ticket.sent_at);
            const min = ms / 60_000;
            const isRed = min >= 10;
            const isYellow = min >= 5;
            return (
              <View
                key={ticket.order_id}
                style={[
                  s.card,
                  isRed ? s.cardRed : isYellow ? s.cardYellow : s.cardNormal,
                ]}
              >
                <View style={s.cardHeader}>
                  <View>
                    <Text style={s.orderNum}>{ticket.order_number}</Text>
                    {ticket.table_label && (
                      <Text style={s.tableLabel}>
                        Table {ticket.table_label}
                      </Text>
                    )}
                  </View>
                  <Text
                    style={[
                      s.timer,
                      isRed ? s.timerRed : isYellow ? s.timerYellow : s.timerNormal,
                    ]}
                  >
                    {formatElapsed(ms)}
                  </Text>
                </View>

                {ticket.items.map((item) => (
                  <View key={item.id} style={s.item}>
                    <View style={s.badge}>
                      <Text style={s.badgeText}>{item.quantity}</Text>
                    </View>
                    <Text style={s.itemName}>{item.item_name}</Text>
                  </View>
                ))}

                <TouchableOpacity
                  style={s.readyBtn}
                  onPress={() => markReady(ticket.order_id)}
                >
                  <Text style={s.readyBtnText}>Order Ready</Text>
                </TouchableOpacity>
              </View>
            );
          })
        )}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: "#0f172a" },
  header: {
    flexDirection: "row", alignItems: "center",
    justifyContent: "space-between",
    paddingHorizontal: 20, paddingTop: 16, paddingBottom: 12,
    borderBottomWidth: 1, borderBottomColor: "#1e293b",
  },
  title: { color: "#fff", fontSize: 20, fontWeight: "900" },
  dot: { width: 12, height: 12, borderRadius: 6 },
  grid: { padding: 12, flexDirection: "row", flexWrap: "wrap", gap: 12 },
  card: {
    width: 280, borderRadius: 16, borderWidth: 2, padding: 16, gap: 8,
  },
  cardNormal: { backgroundColor: "#1e293b", borderColor: "#475569" },
  cardYellow: { backgroundColor: "#451a03", borderColor: "#eab308" },
  cardRed: { backgroundColor: "#450a0a", borderColor: "#ef4444" },
  cardHeader: {
    flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start",
  },
  orderNum: { color: "#fff", fontSize: 20, fontWeight: "900" },
  tableLabel: { color: "#94a3b8", fontSize: 12, marginTop: 2 },
  timer: { fontFamily: "monospace", fontSize: 14, fontWeight: "700" },
  timerNormal: { color: "#94a3b8" },
  timerYellow: { color: "#fbbf24" },
  timerRed: { color: "#f87171" },
  item: { flexDirection: "row", alignItems: "center", gap: 10 },
  badge: {
    width: 28, height: 28, borderRadius: 14, backgroundColor: "#f59e0b",
    alignItems: "center", justifyContent: "center",
  },
  badgeText: { color: "#fff", fontSize: 13, fontWeight: "900" },
  itemName: { color: "#fff", fontSize: 14, flex: 1 },
  readyBtn: {
    backgroundColor: "#16a34a", borderRadius: 12, paddingVertical: 10,
    alignItems: "center", marginTop: 4,
  },
  readyBtnText: { color: "#fff", fontWeight: "700", fontSize: 14 },
  empty: { flex: 1, alignItems: "center", justifyContent: "center", padding: 60 },
  emptyIcon: { fontSize: 48, marginBottom: 12 },
  emptyTitle: { color: "#64748b", fontSize: 18, fontWeight: "700" },
  emptySub: { color: "#475569", fontSize: 14, marginTop: 4 },
});
