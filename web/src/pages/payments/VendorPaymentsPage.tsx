import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { useRestaurantId } from "../../hooks/useRestaurantId";

interface Payment {
  id: number;
  bill_id: number;
  vendor_id: number;
  amount: number;
  method: string;
  scheduled_date: string;
  status: string;
  payment_provider: string;
  remittance_sent: boolean;
}

export default function VendorPaymentsPage() {
  const rid = useRestaurantId();
  const [payments, setPayments] = useState<Payment[]>([]);
  const [loading, setLoading] = useState(true);
  const [cancelling, setCancelling] = useState<number | null>(null);

  useEffect(() => {
    if (!rid) return;
    api
      .get<{ payments: Payment[] }>(`/api/payments/upcoming?restaurant_id=${rid}`)
      .then((r) => setPayments(r.data.payments ?? []))
      .finally(() => setLoading(false));
  }, [rid]);

  const cancelPayment = async (id: number) => {
    setCancelling(id);
    await api.delete(`/api/payments/${id}?restaurant_id=${rid}`);
    setPayments((prev) => prev.filter((p) => p.id !== id));
    setCancelling(null);
  };

  const statusColor = (s: string) => {
    if (s === "settled") return "text-green-600";
    if (s === "failed") return "text-red-600";
    if (s.includes("scheduled")) return "text-blue-600";
    return "text-slate-500";
  };

  return (
    <div className="p-6 max-w-4xl mx-auto">
      <h1 className="text-2xl font-bold text-slate-900 mb-1">Vendor Payments</h1>
      <p className="text-sm text-slate-500 mb-6">Upcoming and recent vendor payment schedule.</p>

      {loading ? (
        <p className="text-slate-400 text-sm">Loading…</p>
      ) : payments.length === 0 ? (
        <p className="text-slate-400 text-sm">No upcoming payments scheduled.</p>
      ) : (
        <div className="space-y-3">
          {payments.map((p) => (
            <div
              key={p.id}
              className="bg-white border border-slate-200 rounded-xl p-4 flex items-center justify-between"
            >
              <div>
                <p className="text-slate-900 font-semibold">
                  ${p.amount.toFixed(2)} via {p.method.toUpperCase()}
                </p>
                <p className="text-slate-500 text-sm">
                  Bill #{p.bill_id} · Scheduled {p.scheduled_date}
                </p>
                <p className={`text-sm font-medium ${statusColor(p.status)}`}>{p.status}</p>
              </div>
              {!["settled", "cancelled", "initiated"].includes(p.status) && (
                <button
                  onClick={() => cancelPayment(p.id)}
                  disabled={cancelling === p.id}
                  className="text-sm px-3 py-1.5 border border-red-300 rounded-lg text-red-600 hover:bg-red-50 disabled:opacity-50 transition-colors"
                >
                  {cancelling === p.id ? "Cancelling…" : "Cancel"}
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
