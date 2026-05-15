import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { useRestaurantId } from "../../hooks/useRestaurantId";

interface RemittanceReport {
  id: number;
  jurisdiction: string;
  period_start: string | null;
  period_end: string | null;
  collected_amount: number;
  rate_source: string;
  status: string;
  filed_at: string | null;
}

export default function TaxRemittancePage() {
  const rid = useRestaurantId();
  const [reports, setReports] = useState<RemittanceReport[]>([]);
  const [loading, setLoading] = useState(true);
  const [filing, setFiling] = useState<number | null>(null);

  useEffect(() => {
    if (!rid) return;
    api
      .get<{ reports: RemittanceReport[] }>(`/api/tax/remittance-report?restaurant_id=${rid}`)
      .then((r) => setReports(r.data.reports ?? []))
      .finally(() => setLoading(false));
  }, [rid]);

  const markFiled = async (id: number) => {
    setFiling(id);
    await api.post(`/api/tax/remittance/${id}/mark-filed?restaurant_id=${rid}`);
    setReports((prev) =>
      prev.map((r) =>
        r.id === id ? { ...r, status: "filed", filed_at: new Date().toISOString() } : r,
      ),
    );
    setFiling(null);
  };

  const exportCsv = (r: RemittanceReport) => {
    const rows = [
      ["Jurisdiction", "Period Start", "Period End", "Collected Amount", "Status"],
      [
        r.jurisdiction,
        r.period_start ?? "",
        r.period_end ?? "",
        r.collected_amount.toFixed(2),
        r.status,
      ],
    ];
    const csv = rows.map((row) => row.join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `tax_remittance_${r.jurisdiction}_${r.period_end}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="p-6 max-w-4xl mx-auto">
      <h1 className="text-2xl font-bold text-slate-900 mb-1">Tax Remittance Reports</h1>
      <p className="text-sm text-slate-500 mb-6">Track collected tax and mark filings as complete.</p>

      {loading ? (
        <p className="text-slate-400 text-sm">Loading…</p>
      ) : reports.length === 0 ? (
        <p className="text-slate-400 text-sm">No remittance reports yet.</p>
      ) : (
        <div className="space-y-3">
          {reports.map((r) => (
            <div key={r.id} className="bg-white border border-slate-200 rounded-xl p-4">
              <div className="flex justify-between items-start">
                <div>
                  <p className="text-slate-900 font-semibold">
                    {r.jurisdiction} — {r.period_start} to {r.period_end}
                  </p>
                  <p className="text-slate-500 text-sm">
                    Collected: ${r.collected_amount.toFixed(2)} · Source: {r.rate_source}
                  </p>
                  <p
                    className={`text-sm font-medium mt-1 ${
                      r.status === "filed" ? "text-green-600" : "text-amber-600"
                    }`}
                  >
                    {r.status === "filed"
                      ? `Filed ${r.filed_at?.slice(0, 10)}`
                      : "Pending"}
                  </p>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={() => exportCsv(r)}
                    className="text-sm px-3 py-1.5 border border-slate-300 rounded-lg text-slate-600 hover:bg-slate-50 transition-colors"
                  >
                    Export CSV
                  </button>
                  {r.status !== "filed" && (
                    <button
                      onClick={() => markFiled(r.id)}
                      disabled={filing === r.id}
                      className="text-sm px-3 py-1.5 bg-green-600 hover:bg-green-500 text-white rounded-lg disabled:opacity-50 transition-colors"
                    >
                      {filing === r.id ? "Marking…" : "Mark Filed"}
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
