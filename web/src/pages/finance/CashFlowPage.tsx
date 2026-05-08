import { useEffect, useState } from "react";
import { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";
import { useRestaurantId } from "../../hooks/useRestaurantId";

interface Obligation {
  due_date: string;
  type: string;
  counterparty: string;
  amount: number;
  frequency: string;
}

interface ProjectionPoint {
  date: string;
  inflow: number;
  outflow: number;
  balance: number;
}

interface CashFlowData {
  start_date: string;
  days: number;
  avg_daily_revenue: number;
  cash_on_hand: number;
  upcoming_obligations: Obligation[];
  projection: ProjectionPoint[];
}

function fmt(n: number) {
  return n.toLocaleString("en-US", { style: "currency", currency: "USD" });
}

const LOW_BALANCE_THRESHOLD = 5000;

export default function CashFlowPage() {
  const rid = useRestaurantId();
  const [horizon, setHorizon] = useState(90);
  const [data, setData] = useState<CashFlowData | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!rid) return;
    setLoading(true);
    api
      .get<CashFlowData>(`/api/finance/cash-flow?restaurant_id=${rid}&days=${horizon}`)
      .then((r) => setData(r.data))
      .finally(() => setLoading(false));
  }, [rid, horizon]);

  const lowBalanceDays =
    data?.projection.filter((p) => p.balance < LOW_BALANCE_THRESHOLD) ?? [];

  return (
    <>
      <TopBar breadcrumb="Finance / Cash Flow" />
      <div className="flex-1 overflow-y-auto p-6">
        {/* Horizon selector */}
        <div className="flex gap-2 mb-6">
          {[30, 60, 90].map((d) => (
            <button
              key={d}
              onClick={() => setHorizon(d)}
              className={`px-4 py-1.5 rounded-lg text-sm font-semibold transition-colors ${
                horizon === d
                  ? "bg-primary-600 text-white"
                  : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-50"
              }`}
            >
              {d}-day
            </button>
          ))}
        </div>

        {loading && (
          <p className="text-sm text-slate-400 animate-pulse">Loading…</p>
        )}

        {data && (
          <>
            {/* Low balance alert */}
            {lowBalanceDays.length > 0 && (
              <div className="mb-5 p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-sm">
                <strong>Cash alert:</strong> {lowBalanceDays.length} day
                {lowBalanceDays.length > 1 ? "s" : ""} projected below{" "}
                {fmt(LOW_BALANCE_THRESHOLD)} — earliest{" "}
                {new Date(lowBalanceDays[0].date).toLocaleDateString()}.
              </div>
            )}

            {/* Summary cards */}
            <div className="grid grid-cols-3 gap-4 mb-6">
              <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-5">
                <p className="text-xs text-slate-400 uppercase tracking-widest mb-1">
                  Avg Daily Revenue
                </p>
                <p className="text-xl font-black">{fmt(data.avg_daily_revenue)}</p>
                <p className="text-[10px] text-slate-400">trailing 4 weeks</p>
              </div>
              <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-5">
                <p className="text-xs text-slate-400 uppercase tracking-widest mb-1">
                  Cash on Hand
                </p>
                <p className="text-xl font-black">{fmt(data.cash_on_hand)}</p>
                <p className="text-[10px] text-slate-400">today's closed orders</p>
              </div>
              <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-5">
                <p className="text-xs text-slate-400 uppercase tracking-widest mb-1">
                  Projected Balance
                </p>
                <p
                  className={`text-xl font-black ${
                    (data.projection[data.projection.length - 1]?.balance ?? 0) < LOW_BALANCE_THRESHOLD
                      ? "text-red-600"
                      : "text-emerald-700"
                  }`}
                >
                  {fmt(data.projection[data.projection.length - 1]?.balance ?? 0)}
                </p>
                <p className="text-[10px] text-slate-400">end of {horizon}-day window</p>
              </div>
            </div>

            {/* Chart */}
            <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-5 mb-6">
              <p className="text-xs font-bold uppercase tracking-widest text-slate-400 mb-3">
                Running Balance
              </p>
              <div className="flex items-end gap-0.5 h-32 overflow-hidden">
                {(() => {
                  const balances = data.projection.map((p) => p.balance);
                  const max = Math.max(...balances, 1);
                  const min = Math.min(...balances, 0);
                  const range = max - min || 1;
                  return data.projection.map((p) => (
                    <div
                      key={p.date}
                      title={`${p.date}: ${fmt(p.balance)}`}
                      className={`flex-1 rounded-t transition-colors ${
                        p.balance < LOW_BALANCE_THRESHOLD
                          ? "bg-amber-400"
                          : "bg-primary-400"
                      }`}
                      style={{
                        height: `${Math.max(2, ((p.balance - min) / range) * 100)}%`,
                      }}
                    />
                  ));
                })()}
              </div>
              <div className="flex justify-between text-[10px] text-slate-400 mt-1">
                <span>Today</span>
                <span>+{horizon} days</span>
              </div>
            </div>

            {/* Upcoming obligations */}
            {data.upcoming_obligations.length > 0 && (
              <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-5">
                <p className="text-xs font-bold uppercase tracking-widest text-slate-400 mb-3">
                  Upcoming Obligations ({data.upcoming_obligations.length})
                </p>
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-xs text-slate-400 border-b border-slate-100">
                      <th className="text-left pb-2">Due Date</th>
                      <th className="text-left pb-2">Type</th>
                      <th className="text-left pb-2">Payee</th>
                      <th className="text-right pb-2">Amount</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.upcoming_obligations.slice(0, 20).map((o, i) => (
                      <tr key={i} className="border-t border-slate-50">
                        <td className="py-1.5 text-slate-600">
                          {new Date(o.due_date).toLocaleDateString()}
                        </td>
                        <td className="py-1.5 capitalize text-slate-500">{o.type}</td>
                        <td className="py-1.5 font-medium">{o.counterparty}</td>
                        <td className="py-1.5 text-right font-mono">{fmt(o.amount)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </>
        )}
      </div>
    </>
  );
}
