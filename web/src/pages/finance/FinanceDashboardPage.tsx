import { useEffect, useState } from "react";
import { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";
import { useRestaurantId } from "../../hooks/useRestaurantId";

interface DashboardData {
  date: string;
  gross_sales: number;
  net_sales: number;
  tax_collected: number;
  tips: number;
  discounts: number;
  order_count: number;
  vs_prior_day: number;
  vs_prior_day_pct: number;
  cash_orders: number;
  card_orders: number;
}

function fmt(n: number) {
  return n.toLocaleString("en-US", { style: "currency", currency: "USD" });
}

function DeltaBadge({ pct, amount }: { pct: number; amount: number }) {
  const up = amount >= 0;
  return (
    <span
      className={`text-xs font-semibold px-1.5 py-0.5 rounded-full ${
        up ? "bg-emerald-100 text-emerald-700" : "bg-red-100 text-red-700"
      }`}
    >
      {up ? "▲" : "▼"} {Math.abs(pct).toFixed(1)}%
    </span>
  );
}

function StatCard({
  label,
  value,
  sub,
  delta,
  deltaPct,
}: {
  label: string;
  value: string;
  sub?: string;
  delta?: number;
  deltaPct?: number;
}) {
  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-5 flex flex-col gap-1">
      <p className="text-xs text-slate-400 font-medium uppercase tracking-widest">{label}</p>
      <p className="text-2xl font-black text-slate-900">{value}</p>
      {delta !== undefined && deltaPct !== undefined && (
        <div className="flex items-center gap-2 mt-0.5">
          <DeltaBadge pct={deltaPct} amount={delta} />
          <span className="text-xs text-slate-400">vs yesterday</span>
        </div>
      )}
      {sub && <p className="text-xs text-slate-500 mt-0.5">{sub}</p>}
    </div>
  );
}

export default function FinanceDashboardPage() {
  const rid = useRestaurantId();
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!rid) return;
    setLoading(true);
    api
      .get<DashboardData>(`/api/finance/dashboard?restaurant_id=${rid}`)
      .then((r) => setData(r.data))
      .catch(() => setError("Failed to load financial data"))
      .finally(() => setLoading(false));
  }, [rid]);

  return (
    <>
      <TopBar breadcrumb="Finance / Today" />
      <div className="flex-1 overflow-y-auto p-6">
        {loading && (
          <p className="text-sm text-slate-400 animate-pulse">Loading…</p>
        )}
        {error && (
          <p className="text-sm text-red-500">{error}</p>
        )}
        {data && (
          <>
            <p className="text-xs text-slate-400 mb-5">
              {new Date(data.date).toLocaleDateString("en-US", {
                weekday: "long",
                year: "numeric",
                month: "long",
                day: "numeric",
              })}
            </p>

            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
              <StatCard
                label="Gross Sales"
                value={fmt(data.gross_sales)}
                delta={data.vs_prior_day}
                deltaPct={data.vs_prior_day_pct}
              />
              <StatCard
                label="Net Sales"
                value={fmt(data.net_sales)}
                sub={`After ${fmt(data.discounts)} discounts`}
              />
              <StatCard
                label="Tax Collected"
                value={fmt(data.tax_collected)}
              />
              <StatCard
                label="Tips"
                value={fmt(data.tips)}
                sub={`${data.order_count} orders`}
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-5">
                <p className="text-xs font-bold uppercase tracking-widest text-slate-400 mb-3">
                  Payment Mix
                </p>
                <div className="space-y-3">
                  <div className="flex justify-between text-sm">
                    <span className="text-slate-600">Cash orders</span>
                    <span className="font-semibold">{data.cash_orders}</span>
                  </div>
                  <div className="flex justify-between text-sm">
                    <span className="text-slate-600">Card / digital orders</span>
                    <span className="font-semibold">{data.card_orders}</span>
                  </div>
                  <div className="flex justify-between text-sm border-t border-slate-100 pt-2">
                    <span className="text-slate-600 font-semibold">Total covers</span>
                    <span className="font-semibold">
                      {data.cash_orders + data.card_orders}
                    </span>
                  </div>
                </div>
              </div>

              <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-5">
                <p className="text-xs font-bold uppercase tracking-widest text-slate-400 mb-3">
                  Avg per Cover
                </p>
                <p className="text-3xl font-black text-slate-900">
                  {data.order_count > 0
                    ? fmt(data.gross_sales / data.order_count)
                    : "$—"}
                </p>
                <p className="text-xs text-slate-400 mt-1">gross per closed order</p>
              </div>
            </div>
          </>
        )}
      </div>
    </>
  );
}
