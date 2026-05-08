import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";

interface Quote {
  quote_id: number;
  vendor_name: string;
  vendor_id: number | null;
  vendor_email: string | null;
  quoted_price: number;
  unit: string;
  min_order_qty: number;
  lead_time_days: number;
  is_locked: boolean;
  is_cheapest: boolean;
}

interface IngredientRow {
  ingredient_name: string;
  quotes: Quote[];
}

interface ComparisonData {
  ingredients: IngredientRow[];
  total_ingredients: number;
}

export default function PriceComparisonPage() {
  const qc = useQueryClient();
  const [lockedIds, setLockedIds] = useState<Set<number>>(new Set());
  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploadForm, setUploadForm] = useState({ vendor_name: "", vendor_email: "", file: null as File | null });
  const [uploadMsg, setUploadMsg] = useState("");

  const { data, isLoading, refetch } = useQuery<ComparisonData>({
    queryKey: ["price-comparison"],
    queryFn: async () =>
      (await api.get<ComparisonData>("/api/procurement/price-comparison")).data,
  });

  // Initialise locked set from server data
  const serverLocked = new Set(
    data?.ingredients.flatMap((i) => i.quotes.filter((q) => q.is_locked).map((q) => q.quote_id)) ?? []
  );
  const effectiveLocked = lockedIds.size > 0 ? lockedIds : serverLocked;

  const lockPrices = useMutation({
    mutationFn: () =>
      api.post("/api/procurement/lock-prices", { quote_ids: [...effectiveLocked] }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["price-comparison"] });
      setLockedIds(new Set());
    },
  });

  async function uploadCatalog(e: React.FormEvent) {
    e.preventDefault();
    if (!uploadForm.file) return;
    const fd = new FormData();
    fd.append("vendor_name", uploadForm.vendor_name);
    fd.append("vendor_email", uploadForm.vendor_email);
    fd.append("file", uploadForm.file);
    const res = await api.post<{ task_id: string }>("/api/vendor-catalog/upload", fd);
    setUploadMsg(`Task queued: ${res.data.task_id}. Refresh in a moment.`);
    setTimeout(() => { refetch(); setUploadOpen(false); setUploadMsg(""); }, 3000);
  }

  function toggleLock(quoteId: number) {
    setLockedIds((prev) => {
      const next = new Set(prev.size > 0 ? prev : serverLocked);
      if (next.has(quoteId)) next.delete(quoteId);
      else next.add(quoteId);
      return next;
    });
  }

  return (
    <div className="p-6 max-w-5xl">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Price Comparison</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Select the best vendor per ingredient, then lock your choices before generating POs.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => setUploadOpen(true)}
            className="border border-slate-200 hover:border-slate-300 text-sm font-semibold px-4 py-2 rounded-lg"
          >
            Upload Catalog
          </button>
          <button
            onClick={() => lockPrices.mutate()}
            disabled={lockPrices.isPending || effectiveLocked.size === 0}
            className="bg-primary-800 hover:bg-primary-900 text-white text-sm font-semibold px-4 py-2 rounded-lg disabled:opacity-50"
          >
            {lockPrices.isPending ? "Locking…" : `Lock ${effectiveLocked.size} selections`}
          </button>
        </div>
      </div>

      {uploadOpen && (
        <div className="card mb-6">
          <h2 className="font-semibold text-slate-800 mb-4">Upload Vendor Price List</h2>
          <form onSubmit={uploadCatalog} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Vendor Name</label>
                <input
                  value={uploadForm.vendor_name}
                  onChange={(e) => setUploadForm((f) => ({ ...f, vendor_name: e.target.value }))}
                  className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
                  required
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Vendor Email</label>
                <input
                  type="email"
                  value={uploadForm.vendor_email}
                  onChange={(e) => setUploadForm((f) => ({ ...f, vendor_email: e.target.value }))}
                  className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
                  required
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">CSV or PDF File</label>
              <input
                type="file"
                accept=".csv,.pdf"
                onChange={(e) => setUploadForm((f) => ({ ...f, file: e.target.files?.[0] ?? null }))}
                className="w-full text-sm"
                required
              />
            </div>
            {uploadMsg && <p className="text-xs text-green-600">{uploadMsg}</p>}
            <div className="flex gap-2">
              <button
                type="submit"
                className="bg-primary-800 hover:bg-primary-900 text-white text-sm font-semibold px-4 py-2 rounded-lg"
              >
                Upload
              </button>
              <button type="button" onClick={() => setUploadOpen(false)} className="text-sm text-slate-500 px-4 py-2">
                Cancel
              </button>
            </div>
          </form>
        </div>
      )}

      {isLoading && <div className="text-slate-400 text-sm">Loading price data…</div>}

      {!isLoading && (!data || data.total_ingredients === 0) && (
        <div className="card text-center py-10 text-slate-400 text-sm">
          No vendor quotes yet. Upload a vendor price list to get started.
        </div>
      )}

      {data && data.total_ingredients > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200">
                <th className="text-left py-2 px-3 text-xs font-semibold text-slate-500 uppercase tracking-wide">
                  Ingredient
                </th>
                <th className="text-left py-2 px-3 text-xs font-semibold text-slate-500 uppercase tracking-wide">
                  Vendor
                </th>
                <th className="text-right py-2 px-3 text-xs font-semibold text-slate-500 uppercase tracking-wide">
                  Price / Unit
                </th>
                <th className="text-right py-2 px-3 text-xs font-semibold text-slate-500 uppercase tracking-wide">
                  MOV
                </th>
                <th className="text-right py-2 px-3 text-xs font-semibold text-slate-500 uppercase tracking-wide">
                  Lead
                </th>
                <th className="py-2 px-3 text-xs font-semibold text-slate-500 uppercase tracking-wide">
                  Select
                </th>
              </tr>
            </thead>
            <tbody>
              {data.ingredients.map((row) =>
                row.quotes.map((q, qi) => (
                  <tr
                    key={q.quote_id}
                    className={`border-b border-slate-100 ${q.is_cheapest ? "bg-green-50" : ""}`}
                  >
                    <td className="py-2 px-3 font-medium text-slate-800">
                      {qi === 0 ? row.ingredient_name : ""}
                    </td>
                    <td className="py-2 px-3 text-slate-600">{q.vendor_name}</td>
                    <td className="py-2 px-3 text-right font-mono text-slate-800">
                      ${q.quoted_price.toFixed(4)}/{q.unit}
                      {q.is_cheapest && (
                        <span className="ml-1 text-xs text-green-600 font-semibold">best</span>
                      )}
                    </td>
                    <td className="py-2 px-3 text-right text-slate-500">{q.min_order_qty}</td>
                    <td className="py-2 px-3 text-right text-slate-500">{q.lead_time_days}d</td>
                    <td className="py-2 px-3 text-center">
                      <input
                        type="checkbox"
                        checked={effectiveLocked.has(q.quote_id)}
                        onChange={() => toggleLock(q.quote_id)}
                        className="accent-primary-800"
                      />
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
