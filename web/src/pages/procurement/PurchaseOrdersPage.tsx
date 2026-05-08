import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";

interface PO {
  id: number;
  po_number: string;
  status: "draft" | "approved" | "sent" | "received" | "cancelled";
  needed_by_date: string | null;
  total_amount: number;
  approved_at: string | null;
  email_sent_at: string | null;
  vendor_name: string;
  vendor_email: string | null;
}

const STATUS_COLORS: Record<string, string> = {
  draft: "bg-slate-100 text-slate-600",
  approved: "bg-blue-100 text-blue-700",
  sent: "bg-purple-100 text-purple-700",
  received: "bg-green-100 text-green-700",
  cancelled: "bg-red-100 text-red-600",
};

export default function PurchaseOrdersPage() {
  const qc = useQueryClient();
  const [generateForm, setGenerateForm] = useState({ plan_id: "", needed_by_date: "" });
  const [generateOpen, setGenerateOpen] = useState(false);
  const [planGenForm, setPlanGenForm] = useState({ date_from: "", date_to: "" });
  const [planMsg, setPlanMsg] = useState("");

  const { data: pos = [], isLoading } = useQuery<PO[]>({
    queryKey: ["procurement-pos"],
    queryFn: async () => (await api.get<PO[]>("/api/procurement/pos")).data,
  });

  const generatePlan = useMutation({
    mutationFn: () =>
      api.post<{ task_id: string }>("/api/quantity-plan/generate", {
        date_from: planGenForm.date_from,
        date_to: planGenForm.date_to,
      }),
    onSuccess: (res) => {
      setPlanMsg(`Plan queued (task: ${res.data.task_id}). Set Plan ID to use it.`);
      setGenerateForm((f) => ({ ...f, plan_id: "" }));
    },
  });

  const generatePos = useMutation({
    mutationFn: () =>
      api.post("/api/procurement/generate-pos", {
        plan_id: Number(generateForm.plan_id),
        needed_by_date: generateForm.needed_by_date,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["procurement-pos"] });
      setGenerateOpen(false);
    },
  });

  const approvePo = useMutation({
    mutationFn: (poId: number) => api.post(`/api/procurement/pos/${poId}/approve`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["procurement-pos"] }),
  });

  return (
    <div className="p-6 max-w-4xl">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Purchase Orders</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            AI-generated POs grouped by vendor. Approve to send to vendor via email.
          </p>
        </div>
        <button
          onClick={() => setGenerateOpen(true)}
          className="bg-primary-800 hover:bg-primary-900 text-white text-sm font-semibold px-4 py-2 rounded-lg"
        >
          Generate POs
        </button>
      </div>

      {generateOpen && (
        <div className="card mb-6 space-y-4">
          <h2 className="font-semibold text-slate-800">Generate Purchase Orders</h2>

          <div className="border border-slate-100 rounded-lg p-4 bg-slate-50 space-y-3">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide">
              Step 1 — Generate Quantity Plan
            </p>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Plan From</label>
                <input
                  type="date"
                  value={planGenForm.date_from}
                  onChange={(e) => setPlanGenForm((f) => ({ ...f, date_from: e.target.value }))}
                  className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Plan To</label>
                <input
                  type="date"
                  value={planGenForm.date_to}
                  onChange={(e) => setPlanGenForm((f) => ({ ...f, date_to: e.target.value }))}
                  className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
                />
              </div>
            </div>
            <button
              onClick={() => generatePlan.mutate()}
              disabled={generatePlan.isPending || !planGenForm.date_from || !planGenForm.date_to}
              className="bg-slate-700 hover:bg-slate-800 text-white text-xs font-semibold px-3 py-1.5 rounded-lg disabled:opacity-50"
            >
              {generatePlan.isPending ? "Queuing…" : "Run Quantity Planner"}
            </button>
            {planMsg && <p className="text-xs text-green-600">{planMsg}</p>}
          </div>

          <div className="border border-slate-100 rounded-lg p-4 bg-slate-50 space-y-3">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide">
              Step 2 — Create POs from Plan
            </p>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Plan ID</label>
                <input
                  type="number"
                  placeholder="Enter plan ID from step 1"
                  value={generateForm.plan_id}
                  onChange={(e) => setGenerateForm((f) => ({ ...f, plan_id: e.target.value }))}
                  className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Needed By Date
                </label>
                <input
                  type="date"
                  value={generateForm.needed_by_date}
                  onChange={(e) => setGenerateForm((f) => ({ ...f, needed_by_date: e.target.value }))}
                  className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
                />
              </div>
            </div>
            {generatePos.isError && (
              <p className="text-xs text-red-600">Failed to generate POs. Check plan ID and locked prices.</p>
            )}
            <div className="flex gap-2">
              <button
                onClick={() => generatePos.mutate()}
                disabled={
                  generatePos.isPending || !generateForm.plan_id || !generateForm.needed_by_date
                }
                className="bg-primary-800 hover:bg-primary-900 text-white text-sm font-semibold px-4 py-2 rounded-lg disabled:opacity-50"
              >
                {generatePos.isPending ? "Generating…" : "Generate Draft POs"}
              </button>
              <button
                onClick={() => setGenerateOpen(false)}
                className="text-sm text-slate-500 px-4 py-2"
              >
                Cancel
              </button>
            </div>
          </div>
        </div>
      )}

      {isLoading && <div className="text-slate-400 text-sm">Loading POs…</div>}

      {!isLoading && pos.length === 0 && (
        <div className="card text-center py-10 text-slate-400 text-sm">
          No purchase orders yet. Lock vendor prices and generate POs.
        </div>
      )}

      <div className="space-y-3">
        {pos.map((po) => (
          <div key={po.id} className="card flex items-center justify-between gap-4">
            <div className="min-w-0">
              <div className="flex items-center gap-2 mb-0.5">
                <span className="text-sm font-bold text-slate-800">{po.po_number}</span>
                <span
                  className={`text-xs font-semibold px-2 py-0.5 rounded-full ${STATUS_COLORS[po.status]}`}
                >
                  {po.status}
                </span>
              </div>
              <div className="text-xs text-slate-500">
                {po.vendor_name}
                {po.vendor_email ? ` · ${po.vendor_email}` : ""}
              </div>
              <div className="text-xs text-slate-400 mt-0.5">
                ${po.total_amount.toFixed(2)} · needed by{" "}
                {po.needed_by_date ?? "TBD"}
                {po.email_sent_at ? ` · emailed ${po.email_sent_at.slice(0, 10)}` : ""}
              </div>
            </div>
            {po.status === "draft" && (
              <button
                onClick={() => approvePo.mutate(po.id)}
                disabled={approvePo.isPending}
                className="shrink-0 bg-primary-800 hover:bg-primary-900 text-white text-xs font-semibold px-3 py-1.5 rounded-lg disabled:opacity-50"
              >
                Approve & Send
              </button>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
