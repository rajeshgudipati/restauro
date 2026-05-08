import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";
import { useRestaurantId } from "../../hooks/useRestaurantId";

interface ShiftSummary {
  id: number;
  status: string;
  opened_at: string | null;
  closed_at: string | null;
  opening_cash: number;
  closing_cash: number | null;
  expected_cash: number;
  variance: number;
  order_count: number;
  gross_sales: number;
  cash_collected: number;
  variance_flagged?: boolean;
}

export default function ShiftPage() {
  const rid = useRestaurantId();
  const navigate = useNavigate();

  const [openingCash, setOpeningCash] = useState("");
  const [closingCash, setClosingCash] = useState("");
  const [currentShiftId, setCurrentShiftId] = useState<number | null>(null);
  const [summary, setSummary] = useState<ShiftSummary | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function openShift() {
    setBusy(true);
    setError("");
    try {
      const res = await api.post<{ id: number }>("/api/shifts/open", {
        restaurant_id: rid,
        opening_cash: parseFloat(openingCash) || 0,
      });
      setCurrentShiftId(res.data.id);
      setOpeningCash("");
    } catch (err: unknown) {
      setError(
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
          "Failed to open shift"
      );
    } finally {
      setBusy(false);
    }
  }

  async function closeShift() {
    if (!currentShiftId) return;
    setBusy(true);
    setError("");
    try {
      await api.post(`/api/shifts/${currentShiftId}/close`, {
        closing_cash: parseFloat(closingCash) || 0,
      });
      await loadSummary(currentShiftId);
      setCurrentShiftId(null);
      setClosingCash("");
    } catch (err: unknown) {
      setError(
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
          "Failed to close shift"
      );
    } finally {
      setBusy(false);
    }
  }

  async function loadSummary(shiftId: number) {
    const res = await api.get<ShiftSummary>(`/api/shifts/${shiftId}/summary`);
    setSummary(res.data);
  }

  return (
    <>
      <TopBar breadcrumb="POS / Shift Management" />
      <div className="flex-1 overflow-y-auto bg-surf p-4 max-w-lg mx-auto">
        {error && (
          <div className="mb-4 p-3 rounded-xl bg-red-50 border border-red-300 text-red-700 text-sm">
            {error}
          </div>
        )}

        {!currentShiftId && !summary && (
          <div className="card p-5">
            <h2 className="font-bold text-slate-800 mb-4">Open New Shift</h2>
            <label className="block text-sm text-slate-600 mb-1">
              Opening Cash ($)
            </label>
            <input
              type="number"
              min="0"
              step="0.01"
              placeholder="0.00"
              value={openingCash}
              onChange={(e) => setOpeningCash(e.target.value)}
              className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm mb-4"
            />
            <button
              onClick={openShift}
              disabled={busy}
              className="w-full py-3 rounded-xl bg-primary-600 hover:bg-primary-700 text-white font-semibold transition-colors disabled:opacity-50"
            >
              {busy ? "Opening…" : "Open Shift"}
            </button>
          </div>
        )}

        {currentShiftId && !summary && (
          <div className="card p-5">
            <div className="flex items-center gap-2 mb-4">
              <div className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse" />
              <h2 className="font-bold text-slate-800">
                Shift #{currentShiftId} is open
              </h2>
            </div>

            <button
              onClick={() => loadSummary(currentShiftId)}
              className="text-sm text-primary-600 underline mb-4 block"
            >
              View running summary
            </button>

            <label className="block text-sm text-slate-600 mb-1">
              Closing Cash ($)
            </label>
            <input
              type="number"
              min="0"
              step="0.01"
              placeholder="0.00"
              value={closingCash}
              onChange={(e) => setClosingCash(e.target.value)}
              className="w-full border border-slate-300 rounded-lg px-3 py-2 text-sm mb-4"
            />
            <button
              onClick={closeShift}
              disabled={busy}
              className="w-full py-3 rounded-xl bg-rose-600 hover:bg-rose-700 text-white font-semibold transition-colors disabled:opacity-50"
            >
              {busy ? "Closing…" : "Close Shift"}
            </button>
          </div>
        )}

        {summary && (
          <div className="card p-5">
            <div className="flex items-center justify-between mb-4">
              <h2 className="font-bold text-slate-800">
                Shift #{summary.id} Summary
              </h2>
              <span
                className={`text-xs font-bold px-2 py-0.5 rounded-full ${
                  summary.status === "open"
                    ? "bg-emerald-100 text-emerald-700"
                    : "bg-slate-200 text-slate-600"
                }`}
              >
                {summary.status}
              </span>
            </div>

            <dl className="space-y-2 text-sm">
              <div className="flex justify-between">
                <dt className="text-slate-500">Orders</dt>
                <dd className="font-semibold">{summary.order_count}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Gross Sales</dt>
                <dd className="font-semibold">${summary.gross_sales.toFixed(2)}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-500">Cash Collected</dt>
                <dd className="font-semibold">${summary.cash_collected.toFixed(2)}</dd>
              </div>
              {summary.status === "closed" && (
                <>
                  <div className="flex justify-between border-t border-slate-200 pt-2">
                    <dt className="text-slate-500">Opening Cash</dt>
                    <dd>${summary.opening_cash.toFixed(2)}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Expected Cash</dt>
                    <dd>${summary.expected_cash.toFixed(2)}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Counted Cash</dt>
                    <dd>${(summary.closing_cash ?? 0).toFixed(2)}</dd>
                  </div>
                  <div
                    className={`flex justify-between font-bold ${
                      summary.variance_flagged ? "text-red-600" : "text-emerald-700"
                    }`}
                  >
                    <dt>Variance</dt>
                    <dd>
                      {summary.variance >= 0 ? "+" : ""}
                      {summary.variance.toFixed(2)}
                      {summary.variance_flagged && " ⚠"}
                    </dd>
                  </div>
                </>
              )}
            </dl>

            <div className="mt-4 space-y-2">
              <button
                onClick={() => navigate(`/pos/shifts/${summary.id}/report`)}
                className="w-full py-2.5 rounded-xl border border-primary-400 text-primary-600 font-semibold text-sm transition-colors hover:bg-primary-50"
              >
                View Full Report
              </button>
              <button
                onClick={() => {
                  setSummary(null);
                  setCurrentShiftId(null);
                }}
                className="w-full py-2.5 rounded-xl bg-primary-600 hover:bg-primary-700 text-white font-semibold text-sm transition-colors"
              >
                Start New Shift
              </button>
            </div>
          </div>
        )}
      </div>
    </>
  );
}
