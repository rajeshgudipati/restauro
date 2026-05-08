import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";
import { useRestaurantId } from "../../hooks/useRestaurantId";

interface Invoice {
  id: number;
  source: string;
  invoice_number: string | null;
  vendor_name: string | null;
  invoice_date: string | null;
  grand_total: number;
  extraction_method: string | null;
  confidence: number;
  approval_status: string;
  created_at: string | null;
}

const STATUS_LABELS: Record<string, { label: string; cls: string }> = {
  pending_extraction: {
    label: "Extracting",
    cls: "bg-blue-100 text-blue-700",
  },
  needs_review: { label: "Needs Review", cls: "bg-amber-100 text-amber-700" },
  pending_review: {
    label: "Pending Review",
    cls: "bg-yellow-100 text-yellow-700",
  },
  pending_owner_approval: {
    label: "Awaiting Owner",
    cls: "bg-orange-100 text-orange-700",
  },
  approved: { label: "Approved", cls: "bg-emerald-100 text-emerald-700" },
};

function StatusBadge({ status }: { status: string }) {
  const meta = STATUS_LABELS[status] ?? {
    label: status,
    cls: "bg-slate-100 text-slate-600",
  };
  return (
    <span
      className={`text-xs font-semibold px-2 py-0.5 rounded-full ${meta.cls}`}
    >
      {meta.label}
    </span>
  );
}

function fmt(n: number) {
  return n.toLocaleString("en-US", { style: "currency", currency: "USD" });
}

export default function InvoiceInboxPage() {
  const rid = useRestaurantId();
  const navigate = useNavigate();
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [loading, setLoading] = useState(true);
  const [statusFilter, setStatusFilter] = useState("");
  const [uploading, setUploading] = useState(false);

  function load() {
    setLoading(true);
    const qs = new URLSearchParams({ restaurant_id: String(rid) });
    if (statusFilter) qs.set("status", statusFilter);
    api
      .get<{ invoices: Invoice[] }>(`/api/invoices?${qs}`)
      .then((r) => setInvoices(r.data.invoices))
      .catch(console.error)
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    if (rid) load();
  }, [rid, statusFilter]);

  async function handleUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    try {
      const form = new FormData();
      form.append("restaurant_id", String(rid));
      form.append("file", file);
      await api.post("/api/invoices/upload", form);
      load();
    } catch {
      alert("Upload failed");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      <TopBar breadcrumb="Invoice Inbox" />
      <div className="flex-1 overflow-y-auto p-6 space-y-4">
        {/* Toolbar */}
        <div className="flex items-center gap-3 flex-wrap">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="border border-slate-200 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
          >
            <option value="">All statuses</option>
            <option value="pending_extraction">Extracting</option>
            <option value="needs_review">Needs Review</option>
            <option value="pending_review">Pending Review</option>
            <option value="pending_owner_approval">Awaiting Owner</option>
            <option value="approved">Approved</option>
          </select>

          <label className="cursor-pointer">
            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg"
              className="hidden"
              onChange={handleUpload}
              disabled={uploading}
            />
            <span
              className={`inline-flex items-center gap-1.5 bg-primary-600 text-white text-sm font-semibold px-4 py-1.5 rounded-lg hover:bg-primary-700 transition-colors ${
                uploading ? "opacity-50 cursor-not-allowed" : ""
              }`}
            >
              {uploading ? "Uploading…" : "Upload Invoice"}
            </span>
          </label>
        </div>

        {/* Table */}
        <div className="bg-white rounded-2xl border border-slate-100 shadow-sm overflow-hidden">
          {loading ? (
            <div className="p-8 text-center text-slate-400 text-sm">
              Loading…
            </div>
          ) : invoices.length === 0 ? (
            <div className="p-8 text-center text-slate-400">
              No invoices found
            </div>
          ) : (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-xs text-slate-400 uppercase tracking-wider border-b border-slate-100 bg-slate-50">
                  <th className="px-5 py-3 text-left">Vendor</th>
                  <th className="px-5 py-3 text-left">Invoice #</th>
                  <th className="px-5 py-3 text-left">Date</th>
                  <th className="px-5 py-3 text-right">Total</th>
                  <th className="px-5 py-3 text-center">Confidence</th>
                  <th className="px-5 py-3 text-center">Status</th>
                  <th className="px-5 py-3 text-center">Source</th>
                </tr>
              </thead>
              <tbody>
                {invoices.map((inv) => (
                  <tr
                    key={inv.id}
                    onClick={() =>
                      navigate(`/invoices/${inv.id}?restaurant_id=${rid}`)
                    }
                    className="border-b border-slate-50 last:border-0 hover:bg-slate-50 cursor-pointer"
                  >
                    <td className="px-5 py-3 font-medium text-slate-800">
                      {inv.vendor_name ?? "—"}
                    </td>
                    <td className="px-5 py-3 text-slate-600">
                      {inv.invoice_number ?? "—"}
                    </td>
                    <td className="px-5 py-3 text-slate-500">
                      {inv.invoice_date ?? "—"}
                    </td>
                    <td className="px-5 py-3 text-right font-semibold text-slate-800">
                      {fmt(inv.grand_total)}
                    </td>
                    <td className="px-5 py-3 text-center">
                      {inv.confidence > 0 ? (
                        <span
                          className={`text-xs font-semibold ${
                            inv.confidence >= 0.8
                              ? "text-emerald-600"
                              : inv.confidence >= 0.5
                                ? "text-amber-600"
                                : "text-red-500"
                          }`}
                        >
                          {(inv.confidence * 100).toFixed(0)}%
                        </span>
                      ) : (
                        <span className="text-xs text-slate-300">—</span>
                      )}
                    </td>
                    <td className="px-5 py-3 text-center">
                      <StatusBadge status={inv.approval_status} />
                    </td>
                    <td className="px-5 py-3 text-center">
                      <span className="text-xs text-slate-400 capitalize">
                        {inv.source}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  );
}
