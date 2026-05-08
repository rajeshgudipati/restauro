import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";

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
  const { user, token } = useAuth();
  const navigate = useNavigate();
  const [payments, setPayments] = useState<Payment[]>([]);
  const [loading, setLoading] = useState(true);
  const [cancelling, setCancelling] = useState<number | null>(null);

  const API = import.meta.env.VITE_API_URL ?? "http://localhost:18001";
  const rid = user?.restaurant_id ?? 1;
  const headers = { Authorization: `Bearer ${token}` };

  useEffect(() => {
    fetch(`${API}/api/payments/upcoming?restaurant_id=${rid}`, { headers })
      .then((r) => r.json())
      .then((d) => setPayments(d.payments ?? []))
      .finally(() => setLoading(false));
  }, [rid]);

  const cancelPayment = async (id: number) => {
    setCancelling(id);
    await fetch(`${API}/api/payments/${id}?restaurant_id=${rid}`, {
      method: "DELETE",
      headers,
    });
    setPayments((prev) => prev.filter((p) => p.id !== id));
    setCancelling(null);
  };

  const statusColor = (s: string) => {
    if (s === "settled") return "text-green-400";
    if (s === "failed") return "text-red-400";
    if (s.includes("scheduled")) return "text-blue-400";
    return "text-gray-400";
  };

  return (
    <div className="p-6 max-w-4xl mx-auto">
      <div className="flex items-center gap-3 mb-6">
        <button onClick={() => navigate(-1)} className="text-gray-400 hover:text-white">
          ←
        </button>
        <h1 className="text-2xl font-semibold text-white">Vendor Payments</h1>
      </div>

      {loading ? (
        <p className="text-gray-400">Loading…</p>
      ) : payments.length === 0 ? (
        <p className="text-gray-400">No upcoming payments scheduled.</p>
      ) : (
        <div className="space-y-3">
          {payments.map((p) => (
            <div
              key={p.id}
              className="bg-surface rounded-lg p-4 flex items-center justify-between"
            >
              <div>
                <p className="text-white font-medium">
                  ${p.amount.toFixed(2)} via {p.method.toUpperCase()}
                </p>
                <p className="text-gray-400 text-sm">
                  Bill #{p.bill_id} · Scheduled {p.scheduled_date}
                </p>
                <p className={`text-sm font-medium ${statusColor(p.status)}`}>{p.status}</p>
              </div>
              {!["settled", "cancelled", "initiated"].includes(p.status) && (
                <button
                  onClick={() => cancelPayment(p.id)}
                  disabled={cancelling === p.id}
                  className="text-sm px-3 py-1 border border-red-800 rounded text-red-400 hover:text-red-300 disabled:opacity-50"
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
