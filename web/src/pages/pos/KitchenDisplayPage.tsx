import { useCallback, useEffect, useRef, useState } from "react";
import { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";
import { getAccessToken } from "../../lib/auth";
import { useRestaurantId } from "../../hooks/useRestaurantId";

interface KitchenItem {
  id: number;
  item_name: string;
  quantity: number;
  status: string;
}

interface KitchenOrder {
  id: number;
  order_number: string;
  table_label: string | null;
  status: string;
  sent_at: string | null;
  items: KitchenItem[];
}

type WsState = "connecting" | "connected" | "disconnected";

function ageMs(isoStr: string | null): number {
  if (!isoStr) return 0;
  return Math.max(0, Date.now() - new Date(isoStr).getTime());
}

function formatElapsed(ms: number): string {
  const s = Math.floor(ms / 1000);
  if (s < 60) return `${s}s`;
  const m = Math.floor(s / 60);
  return `${m}m ${s % 60}s`;
}

function ageColor(ms: number): "green" | "yellow" | "red" {
  const min = ms / 60_000;
  if (min >= 10) return "red";
  if (min >= 5) return "yellow";
  return "green";
}

const BASE_URL = import.meta.env.VITE_API_URL ?? "";

export default function KitchenDisplayPage() {
  const rid = useRestaurantId();
  const [orders, setOrders] = useState<KitchenOrder[]>([]);
  const [wsState, setWsState] = useState<WsState>("disconnected");
  const [allDay, setAllDay] = useState(false);
  const [, setTick] = useState(0);
  const wsRef = useRef<WebSocket | null>(null);
  const retryDelay = useRef(1_000);
  const retryTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const unmounted = useRef(false);

  async function loadOrders() {
    if (!rid) return;
    try {
      const res = await api.get<{ orders: KitchenOrder[] }>(
        `/api/orders?restaurant_id=${rid}&status=in_prep`
      );
      setOrders(res.data.orders ?? []);
    } catch {
      /* ignore */
    }
  }

  const connectWs = useCallback(() => {
    if (unmounted.current || !rid) return;
    const token = getAccessToken();
    if (!token) return;

    const proto = BASE_URL.startsWith("https") ? "wss" : "ws";
    const host = BASE_URL
      ? BASE_URL.replace(/^https?:\/\//, "")
      : window.location.host;
    const url = `${proto}://${host}/ws/${rid}?token=${token}`;

    setWsState("connecting");
    const ws = new WebSocket(url);
    wsRef.current = ws;

    ws.onopen = () => {
      if (unmounted.current) { ws.close(); return; }
      setWsState("connected");
      retryDelay.current = 1_000;
    };

    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data as string) as Record<string, unknown>;

        if (msg.type === "kitchen_ticket") {
          const ticket = msg as {
            type: string;
            order_id: number;
            order_number: string;
            items: { id: number; item_name: string; quantity: number }[];
            sent_at: string;
          };
          setOrders((prev) => {
            const exists = prev.find((o) => o.id === ticket.order_id);
            if (exists) {
              const existingIds = new Set(exists.items.map((i) => i.id));
              const fresh = ticket.items
                .filter((i) => !existingIds.has(i.id))
                .map((i) => ({ ...i, status: "in_prep" }));
              return prev.map((o) =>
                o.id === ticket.order_id
                  ? {
                      ...o,
                      sent_at: o.sent_at ?? ticket.sent_at,
                      items: [...o.items, ...fresh],
                    }
                  : o
              );
            }
            return [
              ...prev,
              {
                id: ticket.order_id,
                order_number: ticket.order_number,
                table_label: null,
                status: "in_prep",
                sent_at: ticket.sent_at,
                items: ticket.items.map((i) => ({ ...i, status: "in_prep" })),
              },
            ];
          });
        } else if (msg.type === "order_updated") {
          const upd = msg as { order_id: number; status: string };
          if (["ready", "closed", "served"].includes(upd.status)) {
            setOrders((prev) => prev.filter((o) => o.id !== upd.order_id));
          }
        }
      } catch {
        /* ignore bad frames */
      }
    };

    ws.onclose = () => {
      if (unmounted.current) return;
      setWsState("disconnected");
      wsRef.current = null;
      const delay = Math.min(retryDelay.current, 30_000);
      retryDelay.current = delay * 2;
      retryTimer.current = setTimeout(connectWs, delay);
    };

    ws.onerror = () => ws.close();
  }, [rid]);

  useEffect(() => {
    unmounted.current = false;
    loadOrders();
    connectWs();

    const ticker = setInterval(() => setTick((t) => t + 1), 1_000);

    return () => {
      unmounted.current = true;
      clearInterval(ticker);
      if (retryTimer.current) clearTimeout(retryTimer.current);
      if (wsRef.current) {
        wsRef.current.onclose = null;
        wsRef.current.close();
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rid]);

  async function markItemReady(orderId: number, itemId: number) {
    const res = await api.patch<{ order_ready: boolean }>(
      `/api/orders/${orderId}/items/${itemId}`,
      { status: "ready" }
    );
    setOrders((prev) => {
      if (res.data.order_ready) {
        return prev.filter((o) => o.id !== orderId);
      }
      return prev.map((o) =>
        o.id === orderId
          ? {
              ...o,
              items: o.items.map((i) =>
                i.id === itemId ? { ...i, status: "ready" } : i
              ),
            }
          : o
      );
    });
  }

  async function markOrderReady(orderId: number) {
    await api.patch(`/api/orders/${orderId}`, { status: "ready" });
    setOrders((prev) => prev.filter((o) => o.id !== orderId));
  }

  // All Day: aggregate pending item quantities across all in-prep orders
  const allDayItems: { item_name: string; total_qty: number }[] = [];
  if (allDay) {
    const agg: Record<string, number> = {};
    for (const o of orders) {
      for (const i of o.items) {
        if (i.status !== "ready") {
          agg[i.item_name] = (agg[i.item_name] ?? 0) + i.quantity;
        }
      }
    }
    for (const [name, qty] of Object.entries(agg)) {
      allDayItems.push({ item_name: name, total_qty: qty });
    }
    allDayItems.sort((a, b) => b.total_qty - a.total_qty);
  }

  const wsDot = {
    connected: "bg-emerald-500",
    connecting: "bg-amber-500 animate-pulse",
    disconnected: "bg-red-500",
  }[wsState];

  return (
    <>
      <TopBar
        breadcrumb="KDS"
        actions={
          <div className="flex items-center gap-3">
            <div
              className={`w-2.5 h-2.5 rounded-full ${wsDot}`}
              title={wsState}
            />
            <button
              onClick={() => setAllDay((v) => !v)}
              className={`px-3 py-1 rounded-lg text-sm font-semibold transition-colors ${
                allDay
                  ? "bg-amber-500 text-white"
                  : "bg-slate-700 text-slate-300 hover:bg-slate-600"
              }`}
            >
              All Day
            </button>
          </div>
        }
      />

      <div className="flex-1 overflow-y-auto bg-slate-900 p-4">
        {allDay ? (
          <div className="max-w-lg mx-auto">
            <p className="text-slate-400 text-xs font-bold uppercase tracking-widest mb-4">
              All Day — {orders.length} ticket{orders.length !== 1 ? "s" : ""}
            </p>
            {allDayItems.length === 0 ? (
              <AllClear />
            ) : (
              <div className="space-y-2">
                {allDayItems.map((item) => (
                  <div
                    key={item.item_name}
                    className="flex items-center gap-4 bg-slate-800 rounded-xl px-4 py-3"
                  >
                    <span className="w-10 h-10 rounded-full bg-amber-500 flex items-center justify-center text-xl font-black text-white shrink-0">
                      {item.total_qty}
                    </span>
                    <span className="text-white text-lg font-semibold">
                      {item.item_name}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        ) : (
          <>
            {orders.length === 0 && <AllClear />}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
              {orders.map((order) => {
                const ms = ageMs(order.sent_at);
                const color = ageColor(ms);
                const isRed = color === "red";
                const isYellow = color === "yellow";

                return (
                  <div
                    key={order.id}
                    className={`rounded-2xl border-2 p-4 ${
                      isRed
                        ? "border-red-500 bg-red-950 animate-pulse"
                        : isYellow
                        ? "border-yellow-500 bg-yellow-950"
                        : "border-slate-600 bg-slate-800"
                    }`}
                  >
                    {/* Header */}
                    <div className="flex justify-between items-start mb-3">
                      <div>
                        <p className="text-white font-black text-xl leading-none">
                          {order.order_number}
                        </p>
                        {order.table_label && (
                          <p className="text-slate-400 text-xs mt-0.5">
                            Table {order.table_label}
                          </p>
                        )}
                      </div>
                      <span
                        className={`text-sm font-mono font-bold ${
                          isRed
                            ? "text-red-400"
                            : isYellow
                            ? "text-yellow-400"
                            : "text-slate-400"
                        }`}
                      >
                        {formatElapsed(ms)}
                      </span>
                    </div>

                    {/* Items — tap badge to mark ready */}
                    <ul className="space-y-1.5 mb-4">
                      {order.items.map((item) => (
                        <li key={item.id} className="flex items-center gap-2">
                          <button
                            onClick={() => markItemReady(order.id, item.id)}
                            disabled={item.status === "ready"}
                            className={`w-7 h-7 rounded-full flex items-center justify-center text-sm font-black shrink-0 transition-colors ${
                              item.status === "ready"
                                ? "bg-emerald-600 cursor-default"
                                : "bg-amber-500 hover:bg-amber-400 active:scale-95"
                            }`}
                            title={
                              item.status === "ready" ? "Done" : "Mark ready"
                            }
                          >
                            {item.status === "ready" ? "✓" : item.quantity}
                          </button>
                          <span
                            className={`text-sm ${
                              item.status === "ready"
                                ? "text-slate-500 line-through"
                                : "text-white"
                            }`}
                          >
                            {item.item_name}
                          </span>
                        </li>
                      ))}
                    </ul>

                    <button
                      onClick={() => markOrderReady(order.id)}
                      className="w-full py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 active:scale-95 text-white font-bold text-sm transition-all"
                    >
                      Order Ready
                    </button>
                  </div>
                );
              })}
            </div>
          </>
        )}
      </div>
    </>
  );
}

function AllClear() {
  return (
    <div className="flex flex-col items-center justify-center h-64 text-slate-500">
      <span className="text-5xl mb-3">✓</span>
      <p className="text-lg font-semibold">All caught up</p>
      <p className="text-sm">No orders in prep</p>
    </div>
  );
}
