import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";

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
  const { user, token } = useAuth();
  const navigate = useNavigate();
  const [reports, setReports] = useState<RemittanceReport[]>([]);
  const [loading, setLoading] = useState(true);
  const [filing, setFiling] = useState<number | null>(null);

  const API = import.meta.env.VITE_API_URL ?? "http://localhost:18001";
  const rid = user?.restaurant_id ?? 1;
  const headers = { Authorization: `Bearer ${token}`, "Content-Type": "application/json" };

  useEffect(() => {
    fetch(`${API}/api/tax/remittance-report?restaurant_id=${rid}`, { headers })
      .then((r) => r.json())
      .then((d) => setReports(d.reports ?? []))
      .finally(() => setLoading(false));
  }, [rid]);

  const markFiled = async (id: number) => {
    setFiling(id);
    await fetch(`${API}/api/tax/remittance/${id}/mark-filed?restaurant_id=${rid}`, {
      method: "POST",
      headers,
    });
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
      <div className="flex items-center gap-3 mb-6">
        <button onClick={() => navigate(-1)} className="text-gray-400 hover:text-white">
          ←
        </button>
        <h1 className="text-2xl font-semibold text-white">Tax Remittance Reports</h1>
      </div>

      {loading ? (
        <p className="text-gray-400">Loading…</p>
      ) : reports.length === 0 ? (
        <p className="text-gray-400">No remittance reports yet.</p>
      ) : (
        <div className="space-y-3">
          {reports.map((r) => (
            <div key={r.id} className="bg-surface rounded-lg p-4">
              <div className="flex justify-between items-start">
                <div>
                  <p className="text-white font-medium">
                    {r.jurisdiction} — {r.period_start} to {r.period_end}
                  </p>
                  <p className="text-gray-400 text-sm">
                    Collected: ${r.collected_amount.toFixed(2)} · Source: {r.rate_source}
                  </p>
                  <p
                    className={`text-sm font-medium mt-1 ${
                      r.status === "filed" ? "text-green-400" : "text-yellow-400"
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
                    className="text-sm px-3 py-1 border border-gray-600 rounded text-gray-300 hover:text-white"
                  >
                    Export CSV
                  </button>
                  {r.status !== "filed" && (
                    <button
                      onClick={() => markFiled(r.id)}
                      disabled={filing === r.id}
                      className="text-sm px-3 py-1 bg-green-800 hover:bg-green-700 text-white rounded disabled:opacity-50"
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
