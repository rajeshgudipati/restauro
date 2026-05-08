import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";

interface ShiftReport {
  shift_id: number;
  status: string;
  opened_at: string | null;
  closed_at: string | null;
  opening_cash: number;
  order_count: number;
  gross_sales: number;
  net_sales: number;
  discounts_total: number;
  tips_total: number;
  comps_total: number;
  voids_total: number;
  cash_total: number;
  card_total: number;
  digital_wallet_total: number;
  payment_breakdown: Record<string, number>;
  top_items: { name: string; qty: number }[];
}

export default function ShiftReportPage() {
  const { shiftId } = useParams<{ shiftId: string }>();
  const [report, setReport] = useState<ShiftReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [downloadingPdf, setDownloadingPdf] = useState(false);

  useEffect(() => {
    api
      .get<ShiftReport>(`/api/shifts/${shiftId}/report`)
      .then((r) => setReport(r.data))
      .finally(() => setLoading(false));
  }, [shiftId]);

  async function downloadPdf() {
    setDownloadingPdf(true);
    try {
      const res = await api.post(
        `/api/shifts/${shiftId}/report/pdf`,
        {},
        { responseType: "blob" }
      );
      const url = URL.createObjectURL(res.data as Blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `shift-${shiftId}-report.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } finally {
      setDownloadingPdf(false);
    }
  }

  if (loading) {
    return (
      <>
        <TopBar breadcrumb={`POS / Shift #${shiftId} Report`} />
        <div className="flex-1 flex items-center justify-center text-slate-400">
          Loading…
        </div>
      </>
    );
  }

  if (!report) {
    return (
      <>
        <TopBar breadcrumb="POS / Shift Report" />
        <div className="flex-1 flex items-center justify-center text-slate-400">
          Shift not found
        </div>
      </>
    );
  }

  return (
    <>
      <TopBar
        breadcrumb={`POS / Shift #${report.shift_id} Report`}
        actions={
          <button
            onClick={downloadPdf}
            disabled={downloadingPdf}
            className="px-3 py-1.5 rounded-lg bg-primary-600 hover:bg-primary-700 text-white text-sm font-semibold disabled:opacity-50 transition-colors"
          >
            {downloadingPdf ? "Generating…" : "Download PDF"}
          </button>
        }
      />
      <div className="flex-1 overflow-y-auto bg-surf p-4">
        <div className="max-w-2xl mx-auto space-y-4">
          {/* Header card */}
          <div className="card p-4">
            <div className="flex justify-between items-start">
              <div>
                <h2 className="text-lg font-bold text-slate-800">
                  Shift #{report.shift_id}
                </h2>
                <p className="text-sm text-slate-500">
                  {report.opened_at
                    ? new Date(report.opened_at).toLocaleString()
                    : ""}
                  {report.closed_at
                    ? ` — ${new Date(report.closed_at).toLocaleString()}`
                    : " (still open)"}
                </p>
              </div>
              <span
                className={`text-xs font-bold px-2 py-0.5 rounded-full ${
                  report.status === "open"
                    ? "bg-emerald-100 text-emerald-700"
                    : "bg-slate-200 text-slate-600"
                }`}
              >
                {report.status}
              </span>
            </div>
          </div>

          {/* Sales summary */}
          <div className="card p-4">
            <h3 className="font-bold text-slate-700 mb-3">Sales Summary</h3>
            <dl className="space-y-2 text-sm">
              {[
                ["Orders", report.order_count],
                ["Gross Sales", `$${report.gross_sales.toFixed(2)}`],
                ["Discounts", `-$${report.discounts_total.toFixed(2)}`],
                ["Net Sales", `$${report.net_sales.toFixed(2)}`],
                ["Tips", `$${report.tips_total.toFixed(2)}`],
                ["Comps", `-$${report.comps_total.toFixed(2)}`],
                ["Voids", `-$${report.voids_total.toFixed(2)}`],
              ].map(([label, val]) => (
                <div key={String(label)} className="flex justify-between">
                  <dt className="text-slate-500">{label}</dt>
                  <dd className="font-semibold">{val}</dd>
                </div>
              ))}
            </dl>
          </div>

          {/* Payment breakdown */}
          <div className="card p-4">
            <h3 className="font-bold text-slate-700 mb-3">Payment Breakdown</h3>
            <dl className="space-y-2 text-sm">
              {Object.entries(report.payment_breakdown).map(([method, amt]) => (
                <div key={method} className="flex justify-between">
                  <dt className="text-slate-500 capitalize">
                    {method.replace("_", " ")}
                  </dt>
                  <dd className="font-semibold">${amt.toFixed(2)}</dd>
                </div>
              ))}
              {Object.keys(report.payment_breakdown).length === 0 && (
                <p className="text-slate-400">No payments recorded</p>
              )}
            </dl>
          </div>

          {/* Top items */}
          {report.top_items.length > 0 && (
            <div className="card p-4">
              <h3 className="font-bold text-slate-700 mb-3">Top Items Sold</h3>
              <ol className="space-y-1.5">
                {report.top_items.map((item, i) => (
                  <li key={item.name} className="flex items-center gap-3 text-sm">
                    <span className="w-5 h-5 rounded-full bg-primary-100 text-primary-700 flex items-center justify-center text-xs font-bold">
                      {i + 1}
                    </span>
                    <span className="flex-1">{item.name}</span>
                    <span className="font-semibold text-slate-600">
                      x{item.qty}
                    </span>
                  </li>
                ))}
              </ol>
            </div>
          )}
        </div>
      </div>
    </>
  );
}
