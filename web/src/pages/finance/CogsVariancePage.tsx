import { useEffect, useState } from "react";
import { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";
import { useRestaurantId } from "../../hooks/useRestaurantId";

interface Snapshot {
  week_start: string;
  ingredient_name: string;
  theoretical_cost: number;
  actual_cost: number;
  variance_pct: number;
  flagged: boolean;
  severity: "ok" | "orange" | "red";
}

interface CogsData {
  weeks: number;
  since: string;
  snapshots: Snapshot[];
}

function fmt(n: number) {
  return n.toLocaleString("en-US", { style: "currency", currency: "USD" });
}

function SeverityBadge({ severity }: { severity: Snapshot["severity"] }) {
  if (severity === "red") {
    return (
      <span className="px-2 py-0.5 rounded-full text-xs font-bold bg-red-100 text-red-700">
        HIGH
      </span>
    );
  }
  if (severity === "orange") {
    return (
      <span className="px-2 py-0.5 rounded-full text-xs font-bold bg-orange-100 text-orange-700">
        MED
      </span>
    );
  }
  return (
    <span className="px-2 py-0.5 rounded-full text-xs font-bold bg-emerald-50 text-emerald-700">
      OK
    </span>
  );
}

export default function CogsVariancePage() {
  const rid = useRestaurantId();
  const [weeks, setWeeks] = useState(4);
  const [data, setData] = useState<CogsData | null>(null);
  const [loading, setLoading] = useState(false);
  const [filter, setFilter] = useState<"all" | "flagged">("all");

  useEffect(() => {
    if (!rid) return;
    setLoading(true);
    api
      .get<CogsData>(`/api/finance/cogs-variance?restaurant_id=${rid}&weeks=${weeks}`)
      .then((r) => setData(r.data))
      .finally(() => setLoading(false));
  }, [rid, weeks]);

  const shown =
    data?.snapshots.filter((s) => filter === "all" || s.flagged) ?? [];

  const flaggedCount = data?.snapshots.filter((s) => s.flagged).length ?? 0;

  return (
    <>
      <TopBar breadcrumb="Finance / COGS Variance" />
      <div className="flex-1 overflow-y-auto p-6">
        <div className="flex items-center justify-between mb-5">
          <div className="flex gap-2">
            {[1, 4, 8, 12].map((w) => (
              <button
                key={w}
                onClick={() => setWeeks(w)}
                className={`px-3 py-1.5 rounded-lg text-sm font-semibold transition-colors ${
                  weeks === w
                    ? "bg-primary-600 text-white"
                    : "bg-white border border-slate-200 text-slate-600 hover:bg-slate-50"
                }`}
              >
                {w}w
              </button>
            ))}
          </div>
          <div className="flex gap-2">
            <button
              onClick={() => setFilter("all")}
              className={`px-3 py-1.5 rounded-lg text-sm font-semibold transition-colors ${
                filter === "all"
                  ? "bg-slate-700 text-white"
                  : "bg-white border border-slate-200 text-slate-600"
              }`}
            >
              All
            </button>
            <button
              onClick={() => setFilter("flagged")}
              className={`px-3 py-1.5 rounded-lg text-sm font-semibold transition-colors ${
                filter === "flagged"
                  ? "bg-red-600 text-white"
                  : "bg-white border border-slate-200 text-slate-600"
              }`}
            >
              Flagged ({flaggedCount})
            </button>
          </div>
        </div>

        {loading && (
          <p className="text-sm text-slate-400 animate-pulse">Loading…</p>
        )}

        {data && shown.length === 0 && (
          <div className="text-center py-16 text-slate-400 text-sm">
            {filter === "flagged"
              ? "No flagged ingredients — variance within target."
              : "No COGS variance data for this period."}
          </div>
        )}

        {data && shown.length > 0 && (
          <div className="bg-white rounded-2xl shadow-sm border border-slate-100 overflow-hidden">
            <table className="w-full text-sm">
              <thead className="bg-slate-50">
                <tr>
                  <th className="py-3 px-4 text-left text-xs font-bold uppercase tracking-widest text-slate-400">
                    Ingredient
                  </th>
                  <th className="py-3 px-4 text-left text-xs font-bold uppercase tracking-widest text-slate-400">
                    Week
                  </th>
                  <th className="py-3 px-4 text-right text-xs font-bold uppercase tracking-widest text-slate-400">
                    Theoretical
                  </th>
                  <th className="py-3 px-4 text-right text-xs font-bold uppercase tracking-widest text-slate-400">
                    Actual
                  </th>
                  <th className="py-3 px-4 text-right text-xs font-bold uppercase tracking-widest text-slate-400">
                    Variance
                  </th>
                  <th className="py-3 px-4 text-center text-xs font-bold uppercase tracking-widest text-slate-400">
                    Status
                  </th>
                </tr>
              </thead>
              <tbody>
                {shown.map((s, i) => (
                  <tr key={i} className="border-t border-slate-100 hover:bg-slate-50">
                    <td className="py-2.5 px-4 font-semibold">{s.ingredient_name}</td>
                    <td className="py-2.5 px-4 text-slate-500">
                      {new Date(s.week_start).toLocaleDateString()}
                    </td>
                    <td className="py-2.5 px-4 text-right font-mono">
                      {fmt(s.theoretical_cost)}
                    </td>
                    <td className="py-2.5 px-4 text-right font-mono">
                      {fmt(s.actual_cost)}
                    </td>
                    <td
                      className={`py-2.5 px-4 text-right font-mono font-semibold ${
                        s.severity === "red"
                          ? "text-red-600"
                          : s.severity === "orange"
                          ? "text-orange-600"
                          : "text-emerald-600"
                      }`}
                    >
                      {s.variance_pct >= 0 ? "+" : ""}
                      {s.variance_pct.toFixed(1)}%
                    </td>
                    <td className="py-2.5 px-4 text-center">
                      <SeverityBadge severity={s.severity} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
