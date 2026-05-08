import { useEffect, useState } from "react";
import { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";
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

function elapsed(isoStr: string | null): string {
  if (!isoStr) return "";
  const secs = Math.floor((Date.now() - new Date(isoStr).getTime()) / 1000);
  if (secs < 60) return `${secs}s`;
  return `${Math.floor(secs / 60)}m ${secs % 60}s`;
}

export default function KitchenDisplayPage() {
  const rid = useRestaurantId();
  const [orders, setOrders] = useState<KitchenOrder[]>([]);
  const [tick, setTick] = useState(0);

  async function load() {
    try {
      const res = await api.get<{ orders: KitchenOrder[] }>(
        `/api/orders?restaurant_id=${rid}&status=in_prep`
      );
      setOrders(res.data.orders ?? []);
    } catch {
      // endpoint may not support list yet — silently ignore
    }
  }

  async function markReady(orderId: number) {
    await api.patch(`/api/orders/${orderId}`, { status: "ready" });
    await load();
  }

  useEffect(() => {
    load();
    const iv = setInterval(() => {
      load();
      setTick((t) => t + 1);
    }, 10_000);
    return () => clearInterval(iv);
  }, [rid]);

  void tick;

  return (
    <>
      <TopBar breadcrumb="POS / Kitchen Display" />
      <div className="flex-1 overflow-y-auto bg-slate-900 p-4">
        {orders.length === 0 && (
          <div className="flex flex-col items-center justify-center h-full text-slate-500">
            <span className="text-4xl mb-3">✓</span>
            <p className="text-lg font-semibold">All caught up</p>
            <p className="text-sm">No orders in prep</p>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {orders.map((order) => {
            const age = order.sent_at
              ? (Date.now() - new Date(order.sent_at).getTime()) / 60000
              : 0;
            const urgent = age > 10;

            return (
              <div
                key={order.id}
                className={`rounded-2xl border-2 p-4 ${
                  urgent
                    ? "border-red-500 bg-red-950"
                    : "border-slate-600 bg-slate-800"
                }`}
              >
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
                  <div
                    className={`text-sm font-mono font-bold ${
                      urgent ? "text-red-400" : "text-slate-400"
                    }`}
                  >
                    {elapsed(order.sent_at)}
                  </div>
                </div>

                <ul className="space-y-1.5 mb-4">
                  {order.items
                    .filter((i) => i.status !== "voided")
                    .map((item) => (
                      <li
                        key={item.id}
                        className="flex items-center gap-2 text-white"
                      >
                        <span
                          className={`w-7 h-7 rounded-full flex items-center justify-center text-sm font-black ${
                            item.status === "ready"
                              ? "bg-emerald-600"
                              : "bg-amber-500"
                          }`}
                        >
                          {item.quantity}
                        </span>
                        <span className="text-sm">{item.item_name}</span>
                      </li>
                    ))}
                </ul>

                <button
                  onClick={() => markReady(order.id)}
                  className="w-full py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-sm transition-colors"
                >
                  Mark Ready
                </button>
              </div>
            );
          })}
        </div>
      </div>
    </>
  );
}
