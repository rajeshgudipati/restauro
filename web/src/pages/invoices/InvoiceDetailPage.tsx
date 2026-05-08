import { useEffect, useState } from "react";
import { useParams, useSearchParams, useNavigate } from "react-router-dom";
import { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";
import { useAuth } from "../../hooks/useAuth";

interface LineItem {
  id: number;
  description: string;
  qty: number;
  unit_price: number;
  total: number;
  matched_po_line_id: number | null;
  discrepancy_flag: boolean;
  discrepancy_pct: number;
}

interface InvoiceDetail {
  id: number;
  source: string;
  raw_file_url: string | null;
  invoice_number: string | null;
  vendor_name: string | null;
  invoice_date: string | null;
  due_date: string | null;
  grand_total: number;
  extraction_method: string | null;
  confidence: number;
  po_match_id: number | null;
  approval_status: string;
  manager_approved_by: number | null;
  manager_approved_at: string | null;
  owner_approved_by: number | null;
  owner_approved_at: string | null;
  line_items: LineItem[];
}

function fmt(n: number) {
  return n.toLocaleString("en-US", { style: "currency", currency: "USD" });
}

const STATUS_LABELS: Record<string, { label: string; cls: string }> = {
  pending_extraction: { label: "Extracting…", cls: "bg-blue-100 text-blue-700" },
  needs_review: { label: "Needs Review", cls: "bg-amber-100 text-amber-700" },
  pending_review: { label: "Pending Review", cls: "bg-yellow-100 text-yellow-700" },
  pending_owner_approval: { label: "Awaiting Owner", cls: "bg-orange-100 text-orange-700" },
  approved: { label: "Approved", cls: "bg-emerald-100 text-emerald-700" },
};

export default function InvoiceDetailPage() {
  const { invoiceId } = useParams<{ invoiceId: string }>();
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const rid = parseInt(params.get("restaurant_id") ?? "1", 10);

  const [invoice, setInvoice] = useState<InvoiceDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [approving, setApproving] = useState(false);
  const [error, setError] = useState("");

  function load() {
    setLoading(true);
    api
      .get<InvoiceDetail>(`/api/invoices/${invoiceId}?restaurant_id=${rid}`)
      .then((r) => setInvoice(r.data))
      .catch(console.error)
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    if (invoiceId) load();
  }, [invoiceId, rid]);

  async function approve() {
    if (!invoice) return;
    setApproving(true);
    setError("");
    try {
      const r = await api.post<{ approval_status: string }>(
        `/api/invoices/${invoice.id}/approve`,
        { restaurant_id: rid }
      );
      setInvoice((prev) =>
        prev ? { ...prev, approval_status: r.data.approval_status } : prev
      );
    } catch (e: unknown) {
      setError(
        (e as { response?: { data?: { detail?: string } } })?.response?.data
          ?.detail ?? "Approval failed"
      );
    } finally {
      setApproving(false);
    }
  }

  if (loading) {
    return (
      <div className="flex-1 flex flex-col overflow-hidden">
        <TopBar breadcrumb="Invoice" />
        <div className="flex-1 flex items-center justify-center text-slate-400">
          Loading…
        </div>
      </div>
    );
  }

  if (!invoice) {
    return (
      <div className="flex-1 flex flex-col overflow-hidden">
        <TopBar breadcrumb="Invoice Detail" />
        <div className="flex-1 flex items-center justify-center text-slate-400">
          Invoice not found
        </div>
      </div>
    );
  }

  const status = STATUS_LABELS[invoice.approval_status] ?? {
    label: invoice.approval_status,
    cls: "bg-slate-100 text-slate-600",
  };
  const canApprove = ["pending_review", "needs_review", "pending_extraction", "pending_owner_approval"].includes(
    invoice.approval_status
  );
  const role = user?.role ?? "";
  const showApprove =
    canApprove &&
    (role === "owner" ||
      (role === "manager" && invoice.approval_status !== "pending_owner_approval"));

  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      <TopBar breadcrumb="Invoice Detail" />
      <div className="flex-1 overflow-y-auto p-6 space-y-5 max-w-4xl mx-auto w-full">
        {/* Back */}
        <button
          onClick={() => navigate(`/invoices?restaurant_id=${rid}`)}
          className="text-sm text-primary-600 hover:underline flex items-center gap-1"
        >
          ← Invoice Inbox
        </button>

        {/* Header card */}
        <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-6">
          <div className="flex items-start justify-between gap-4">
            <div>
              <h2 className="text-xl font-black text-slate-900">
                {invoice.vendor_name ?? "Unknown Vendor"}
              </h2>
              <p className="text-slate-500 text-sm mt-0.5">
                Invoice {invoice.invoice_number ?? "—"} ·{" "}
                {invoice.invoice_date ?? "no date"}
              </p>
            </div>
            <span className={`text-sm font-semibold px-3 py-1 rounded-full ${status.cls}`}>
              {status.label}
            </span>
          </div>

          <div className="mt-5 grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div>
              <p className="text-xs text-slate-400 uppercase tracking-widest font-medium">
                Grand Total
              </p>
              <p className="text-2xl font-black text-slate-900 mt-0.5">
                {fmt(invoice.grand_total)}
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-400 uppercase tracking-widest font-medium">
                Due Date
              </p>
              <p className="text-sm font-semibold text-slate-700 mt-0.5">
                {invoice.due_date ?? "—"}
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-400 uppercase tracking-widest font-medium">
                Confidence
              </p>
              <p
                className={`text-sm font-semibold mt-0.5 ${
                  invoice.confidence >= 0.8
                    ? "text-emerald-600"
                    : invoice.confidence >= 0.5
                      ? "text-amber-600"
                      : "text-red-500"
                }`}
              >
                {invoice.confidence > 0
                  ? (invoice.confidence * 100).toFixed(0) + "%"
                  : "—"}
              </p>
            </div>
            <div>
              <p className="text-xs text-slate-400 uppercase tracking-widest font-medium">
                Source
              </p>
              <p className="text-sm font-semibold text-slate-700 mt-0.5 capitalize">
                {invoice.source}
              </p>
            </div>
          </div>

          {/* Approval trail */}
          {(invoice.manager_approved_at || invoice.owner_approved_at) && (
            <div className="mt-4 pt-4 border-t border-slate-100 text-xs text-slate-500 space-y-1">
              {invoice.manager_approved_at && (
                <p>
                  Manager approved{" "}
                  {new Date(invoice.manager_approved_at).toLocaleString()}
                </p>
              )}
              {invoice.owner_approved_at && (
                <p>
                  Owner approved{" "}
                  {new Date(invoice.owner_approved_at).toLocaleString()}
                </p>
              )}
            </div>
          )}

          {/* Approve button */}
          {showApprove && (
            <div className="mt-5 flex items-center gap-3">
              <button
                disabled={approving}
                onClick={approve}
                className="bg-primary-600 text-white font-semibold px-5 py-2 rounded-lg hover:bg-primary-700 disabled:opacity-50 text-sm"
              >
                {approving ? "Approving…" : "Approve Invoice"}
              </button>
              {error && (
                <p className="text-sm text-red-500">{error}</p>
              )}
            </div>
          )}
        </div>

        {/* Line items */}
        <div className="bg-white rounded-2xl border border-slate-100 shadow-sm overflow-hidden">
          <div className="px-5 py-3 border-b border-slate-100 bg-slate-50">
            <h3 className="font-semibold text-slate-700 text-sm">
              Line Items ({invoice.line_items.length})
            </h3>
          </div>
          {invoice.line_items.length === 0 ? (
            <div className="p-6 text-sm text-slate-400 text-center">
              No line items extracted yet
            </div>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-xs text-slate-400 uppercase tracking-wider border-b border-slate-100">
                  <th className="px-5 py-2.5 text-left">Description</th>
                  <th className="px-5 py-2.5 text-right">Qty</th>
                  <th className="px-5 py-2.5 text-right">Unit Price</th>
                  <th className="px-5 py-2.5 text-right">Total</th>
                  <th className="px-5 py-2.5 text-center">Match</th>
                </tr>
              </thead>
              <tbody>
                {invoice.line_items.map((ln) => (
                  <tr
                    key={ln.id}
                    className={`border-b border-slate-50 last:border-0 ${
                      ln.discrepancy_flag ? "bg-red-50" : ""
                    }`}
                  >
                    <td className="px-5 py-2.5 text-slate-700">
                      {ln.description}
                      {ln.discrepancy_flag && (
                        <span className="ml-2 text-xs text-red-500 font-semibold">
                          ⚠ {ln.discrepancy_pct.toFixed(1)}% off
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-2.5 text-right text-slate-600">
                      {ln.qty}
                    </td>
                    <td className="px-5 py-2.5 text-right text-slate-600">
                      {fmt(ln.unit_price)}
                    </td>
                    <td className="px-5 py-2.5 text-right font-semibold text-slate-800">
                      {fmt(ln.total)}
                    </td>
                    <td className="px-5 py-2.5 text-center">
                      {ln.matched_po_line_id ? (
                        <span className="text-xs text-emerald-600 font-semibold">
                          PO #{ln.matched_po_line_id}
                        </span>
                      ) : (
                        <span className="text-xs text-slate-300">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
              <tfoot>
                <tr className="bg-slate-50 border-t border-slate-200">
                  <td
                    colSpan={3}
                    className="px-5 py-2.5 text-right text-xs font-bold text-slate-500 uppercase tracking-wider"
                  >
                    Grand Total
                  </td>
                  <td className="px-5 py-2.5 text-right font-black text-slate-900">
                    {fmt(invoice.grand_total)}
                  </td>
                  <td />
                </tr>
              </tfoot>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
