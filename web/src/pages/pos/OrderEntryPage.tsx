import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";
import { useAuth } from "../../hooks/useAuth";
import { useRestaurantId } from "../../hooks/useRestaurantId";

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
  table_id: number | null;
  guest_count: number;
  subtotal: number;
  tax: number;
  total: number;
  payment_status: string;
  items: OrderItem[];
}

interface MenuItem {
  id: number;
  name: string;
  price: number;
  category_name: string;
}

interface MenuCategory {
  name: string;
  items: { id: number; name: string; price: number }[];
}

export default function OrderEntryPage() {
  const { orderId } = useParams<{ orderId: string }>();
  const { user } = useAuth();
  const rid = useRestaurantId();
  const navigate = useNavigate();

  const [order, setOrder] = useState<Order | null>(null);
  const [menuItems, setMenuItems] = useState<MenuItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [paying, setPaying] = useState(false);
  const [tender, setTender] = useState("");
  const [busyItem, setBusyItem] = useState<number | null>(null);

  async function loadOrder() {
    const res = await api.get<Order>(`/api/orders/${orderId}`);
    setOrder(res.data);
  }

  async function loadMenu() {
    try {
      const res = await api.get<{ categories: MenuCategory[] }>(
        `/api/menu/active?restaurant_id=${rid}`
      );
      const flat: MenuItem[] = [];
      for (const cat of res.data.categories ?? []) {
        for (const item of cat.items ?? []) {
          flat.push({ id: item.id, name: item.name, price: item.price, category_name: cat.name });
        }
      }
      setMenuItems(flat);
    } catch {
      // no active menu
    }
  }

  useEffect(() => {
    Promise.all([loadOrder(), loadMenu()]).finally(() => setLoading(false));
  }, [orderId]);

  async function addItem(menuItemId: number) {
    setBusyItem(menuItemId);
    await api.post(`/api/orders/${orderId}/items`, {
      items: [{ menu_item_id: menuItemId, quantity: 1 }],
    });
    await loadOrder();
    setBusyItem(null);
  }

  async function sendToKitchen() {
    await api.post(`/api/orders/${orderId}/send-to-kitchen`);
    await loadOrder();
  }

  async function voidItem(itemId: number) {
    if (!confirm("Void this item?")) return;
    await api.post(`/api/orders/${orderId}/void-item`, {
      order_item_id: itemId,
      reason: "manager void",
    });
    await loadOrder();
  }

  async function pay() {
    const amount = parseFloat(tender);
    if (isNaN(amount) || amount <= 0) return;
    setPaying(true);
    try {
      const res = await api.post<{ change_due: number }>(`/api/orders/${orderId}/payment`, {
        amount_tendered: amount,
      });
      alert(`Paid! Change due: $${res.data.change_due.toFixed(2)}`);
      navigate("/pos/floor-plan");
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        "Payment failed";
      alert(msg);
    } finally {
      setPaying(false);
    }
  }

  const isManager = user?.role === "manager" || user?.role === "owner";
  const activeItems = order?.items.filter((i) => i.status !== "voided") ?? [];
  const isPaid = order?.payment_status === "paid";

  if (loading) {
    return (
      <>
        <TopBar breadcrumb="POS / Order" />
        <div className="flex-1 flex items-center justify-center text-slate-400">
          Loading…
        </div>
      </>
    );
  }

  if (!order) {
    return (
      <>
        <TopBar breadcrumb="POS / Order" />
        <div className="flex-1 flex items-center justify-center text-slate-400">
          Order not found
        </div>
      </>
    );
  }

  return (
    <>
      <TopBar breadcrumb={`POS / ${order.order_number}`} />
      <div className="flex-1 overflow-hidden bg-surf">
        <div className="grid grid-cols-1 lg:grid-cols-2 h-full">
          {/* Left: menu items */}
          <div className="border-r border-slate-200 overflow-y-auto p-3">
            <p className="text-xs font-bold uppercase tracking-widest text-slate-400 mb-2">
              Add Items
            </p>
            {menuItems.length === 0 && (
              <p className="text-slate-400 text-sm">No active menu found.</p>
            )}
            {Array.from(new Set(menuItems.map((m) => m.category_name))).map((cat) => (
              <div key={cat} className="mb-3">
                <p className="text-[10px] font-bold uppercase tracking-widest text-slate-500 mb-1">
                  {cat}
                </p>
                <div className="space-y-1">
                  {menuItems
                    .filter((m) => m.category_name === cat)
                    .map((item) => (
                      <button
                        key={item.id}
                        onClick={() => addItem(item.id)}
                        disabled={busyItem === item.id || isPaid}
                        className="w-full flex justify-between items-center px-3 py-2 rounded-lg bg-white border border-slate-200 hover:border-primary-400 hover:bg-primary-50 transition-colors text-sm disabled:opacity-50"
                      >
                        <span>{item.name}</span>
                        <span className="font-mono text-slate-600">
                          ${item.price.toFixed(2)}
                        </span>
                      </button>
                    ))}
                </div>
              </div>
            ))}
          </div>

          {/* Right: order summary */}
          <div className="flex flex-col p-3 overflow-y-auto">
            <p className="text-xs font-bold uppercase tracking-widest text-slate-400 mb-2">
              Order — {order.status.replace("_", " ")}
            </p>

            <div className="flex-1 space-y-1">
              {activeItems.length === 0 && (
                <p className="text-slate-400 text-sm">No items yet.</p>
              )}
              {order.items.map((item) => (
                <div
                  key={item.id}
                  className={`flex justify-between items-center px-3 py-2 rounded-lg border text-sm ${
                    item.status === "voided"
                      ? "opacity-40 bg-slate-100 border-slate-200 line-through"
                      : "bg-white border-slate-200"
                  }`}
                >
                  <span>
                    {item.quantity}× {item.item_name}
                  </span>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-slate-600">
                      ${(item.quantity * item.unit_price).toFixed(2)}
                    </span>
                    {isManager && item.status !== "voided" && !isPaid && (
                      <button
                        onClick={() => voidItem(item.id)}
                        className="text-red-500 text-xs hover:text-red-700"
                      >
                        Void
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>

            {/* Totals */}
            <div className="mt-3 border-t border-slate-200 pt-3 space-y-1 text-sm">
              <div className="flex justify-between text-slate-600">
                <span>Subtotal</span>
                <span>${order.subtotal.toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>Tax</span>
                <span>${order.tax.toFixed(2)}</span>
              </div>
              <div className="flex justify-between font-bold text-base">
                <span>Total</span>
                <span>${order.total.toFixed(2)}</span>
              </div>
            </div>

            {/* Actions */}
            {!isPaid && (
              <div className="mt-3 space-y-2">
                {activeItems.some((i) => i.status === "pending") && (
                  <button
                    onClick={sendToKitchen}
                    className="w-full py-2.5 rounded-xl bg-amber-500 hover:bg-amber-600 text-white font-semibold text-sm transition-colors"
                  >
                    Send to Kitchen
                  </button>
                )}

                {order.total > 0 && (
                  <div className="flex gap-2">
                    <input
                      type="number"
                      min="0"
                      step="0.01"
                      placeholder="Amount tendered"
                      value={tender}
                      onChange={(e) => setTender(e.target.value)}
                      className="flex-1 border border-slate-300 rounded-lg px-3 py-2 text-sm"
                    />
                    <button
                      onClick={pay}
                      disabled={paying || !tender}
                      className="px-4 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-semibold text-sm transition-colors disabled:opacity-50"
                    >
                      Pay
                    </button>
                  </div>
                )}
              </div>
            )}

            {isPaid && (
              <div className="mt-3 py-3 rounded-xl bg-emerald-50 border border-emerald-300 text-center text-emerald-700 font-semibold">
                Paid
              </div>
            )}
          </div>
        </div>
      </div>
    </>
  );
}
