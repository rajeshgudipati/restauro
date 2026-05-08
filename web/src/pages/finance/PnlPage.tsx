import { useEffect, useState } from "react";
import { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";
import { useRestaurantId } from "../../hooks/useRestaurantId";

type Period = "week" | "month" | "quarter" | "ytd";

interface PnlCurrent {
  gross_revenue: number;
  net_revenue: number;
  cash_revenue: number;
  card_revenue: number;
  tax_collected: number;
  cogs: number;
  gross_profit: number;
  opex: number;
  net_income: number;
}

interface PnlPrior {
  gross_revenue: number;
  net_revenue: number;
  tax_collected: number;
}

interface DailyRevenue {
  date: string;
  gross: number;
}

interface PnlData {
  period: Period;
  start: string;
  end: string;
  current: PnlCurrent;
  prior: PnlPrior;
  daily_revenue: DailyRevenue[];
}

function fmt(n: number) {
  return n.toLocaleString("en-US", { style: "currency", currency: "USD" });
}

function PnlRow({
  label,
  value,
  prior,
  bold,
  indent,
}: {
  label: string;
  value: number;
  prior?: number;
  bold?: boolean;
  indent?: boolean;
}) {
  const delta = prior !== undefined ? value - prior : undefined;
  const deltaPct =
    delta !== undefined && prior && prior !== 0
      ? (delta / Math.abs(prior)) * 100
      : undefined;

  return (
    <tr className={`${bold ? "font-bold" : ""} border-t border-slate-100`}>
      <td className={`py-2 text-sm text-slate-700 ${indent ? "pl-6" : ""}`}>
        {label}
      </td>
      <td className="py-2 text-sm text-right font-mono">{fmt(value)}</td>
      {prior !== undefined && (
        <td className="py-2 text-sm text-right font-mono text-slate-400">
          {fmt(prior)}
        </td>
      )}
      {deltaPct !== undefined && (
        <td
          className={`py-2 text-xs text-right font-semibold ${
            delta! >= 0 ? "text-emerald-600" : "text-red-600"
          }`}
        >
          {delta! >= 0 ? "+" : ""}
          {deltaPct.toFixed(1)}%
        </td>
      )}
    </tr>
  );
}

export default function PnlPage() {
  const rid = useRestaurantId();
  const [period, setPeriod] = useState<Period>("month");
  const [data, setData] = useState<PnlData | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!rid) return;
    setLoading(true);
    api
      .get<PnlData>(`/api/finance/pnl?restaurant_id=${rid}&period=${period}`)
      .then((r) => setData(r.data))
      .finally(() => setLoading(false));
  }, [rid, period]);

  const PERIODS: { label: string; value: Period }[] = [
    { label: "Week", value: "week" },
    { label: "Month", value: "month" },
    { label: "Quarter", value: "quarter" },
    { label: "YTD", value: "ytd" },
  ];

  return (
    <>
      <TopBar breadcrumb="Finance / P&L" />
      <div className="flex-1 overflow-y-auto p-6">
        {/* Period selector */}
        <div className="flex gap-2 mb-6">
          {PERIODS.map((p) => (
            <button
              key={p.value}
              onClick={() => setPeriod(p.value)}
              className={`px-4 py-1.5 rounded-lg text-sm font-semibold transition-colors ${
                period === p.value
                  ? "bg-primary-600 text-white"
                  : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-50"
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>

        {loading && (
          <p className="text-sm text-slate-400 animate-pulse">Loading…</p>
        )}

        {data && (
          <>
            <p className="text-xs text-slate-400 mb-4">
              {new Date(data.start).toLocaleDateString()} –{" "}
              {new Date(data.end).toLocaleDateString()}
            </p>

            <div className="bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden mb-6">
              <table className="w-full">
                <thead>
                  <tr className="bg-slate-50">
                    <th className="py-3 px-4 text-left text-xs font-bold uppercase tracking-widest text-slate-400">
                      Line Item
                    </th>
                    <th className="py-3 px-4 text-right text-xs font-bold uppercase tracking-widest text-slate-400">
                      Current
                    </th>
                    <th className="py-3 px-4 text-right text-xs font-bold uppercase tracking-widest text-slate-400">
                      Prior
                    </th>
                    <th className="py-3 px-4 text-right text-xs font-bold uppercase tracking-widest text-slate-400">
                      Δ
                    </th>
                  </tr>
                </thead>
                <tbody className="px-4">
                  <PnlRow
                    label="Gross Revenue"
                    value={data.current.gross_revenue}
                    prior={data.prior.gross_revenue}
                    bold
                  />
                  <PnlRow
                    label="Tax Collected"
                    value={data.current.tax_collected}
                    prior={data.prior.tax_collected}
                    indent
                  />
                  <PnlRow
                    label="Net Revenue"
                    value={data.current.net_revenue}
                    prior={data.prior.net_revenue}
                    bold
                  />
                  <PnlRow
                    label="COGS"
                    value={data.current.cogs}
                    indent
                  />
                  <PnlRow
                    label="Gross Profit"
                    value={data.current.gross_profit}
                    bold
                  />
                  <PnlRow
                    label="Operating Expenses"
                    value={data.current.opex}
                    indent
                  />
                  <PnlRow
                    label="Net Income"
                    value={data.current.net_income}
                    bold
                  />
                </tbody>
              </table>
            </div>

            {/* Daily revenue mini chart */}
            {data.daily_revenue.length > 0 && (
              <div className="bg-white rounded-2xl shadow-sm border border-slate-100 p-5">
                <p className="text-xs font-bold uppercase tracking-widest text-slate-400 mb-3">
                  Daily Revenue
                </p>
                <div className="flex items-end gap-1 h-24">
                  {(() => {
                    const max = Math.max(...data.daily_revenue.map((d) => d.gross), 1);
                    return data.daily_revenue.map((d) => (
                      <div
                        key={d.date}
                        title={`${d.date}: ${fmt(d.gross)}`}
                        className="flex-1 bg-primary-400 rounded-t hover:bg-primary-600 transition-colors"
                        style={{ height: `${Math.max(4, (d.gross / max) * 100)}%` }}
                      />
                    ));
                  })()}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </>
  );
}
