import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { useRestaurantId } from "../../hooks/useRestaurantId";

interface WasteForm {
  ingredient_name: string;
  quantity: string;
  unit: string;
  reason: string;
  estimated_cost: string;
}

const REASONS = [
  { value: "spoilage", label: "Spoilage" },
  { value: "overprep", label: "Over-Preparation" },
  { value: "dropped", label: "Dropped / Damaged" },
  { value: "expired", label: "Expired" },
];

const EMPTY: WasteForm = {
  ingredient_name: "",
  quantity: "",
  unit: "kg",
  reason: "spoilage",
  estimated_cost: "",
};

export default function WastePage() {
  const restaurantId = useRestaurantId();
  const qc = useQueryClient();
  const [form, setForm] = useState<WasteForm>(EMPTY);
  const [successMsg, setSuccessMsg] = useState("");

  const logWaste = useMutation({
    mutationFn: () =>
      api.post("/api/waste", {
        restaurant_id: restaurantId,
        ingredient_name: form.ingredient_name,
        quantity: parseFloat(form.quantity),
        unit: form.unit,
        reason: form.reason,
        estimated_cost: parseFloat(form.estimated_cost || "0"),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["inventory-live"] });
      setSuccessMsg(`Waste logged: ${form.quantity} ${form.unit} of ${form.ingredient_name}`);
      setForm(EMPTY);
      setTimeout(() => setSuccessMsg(""), 4000);
    },
  });

  const canSubmit =
    form.ingredient_name.trim() && form.quantity && parseFloat(form.quantity) > 0;

  return (
    <div className="p-6 max-w-lg">
      <div className="mb-6">
        <h1 className="text-xl font-bold text-slate-900">Log Waste</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Record ingredient waste. Stock levels are updated automatically.
        </p>
      </div>

      <div className="card space-y-4">
        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">
            Ingredient
          </label>
          <input
            type="text"
            value={form.ingredient_name}
            onChange={(e) => setForm((f) => ({ ...f, ingredient_name: e.target.value }))}
            placeholder="e.g. Chicken Breast"
            className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
          />
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">
              Quantity
            </label>
            <input
              type="number"
              min="0"
              step="0.1"
              value={form.quantity}
              onChange={(e) => setForm((f) => ({ ...f, quantity: e.target.value }))}
              className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Unit</label>
            <input
              type="text"
              value={form.unit}
              onChange={(e) => setForm((f) => ({ ...f, unit: e.target.value }))}
              className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">Reason</label>
          <select
            value={form.reason}
            onChange={(e) => setForm((f) => ({ ...f, reason: e.target.value }))}
            className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
          >
            {REASONS.map((r) => (
              <option key={r.value} value={r.value}>
                {r.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-600 mb-1">
            Estimated Cost ($)
          </label>
          <input
            type="number"
            min="0"
            step="0.01"
            value={form.estimated_cost}
            onChange={(e) => setForm((f) => ({ ...f, estimated_cost: e.target.value }))}
            placeholder="0.00"
            className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
          />
        </div>

        {logWaste.isError && (
          <p className="text-xs text-red-600">Failed to log waste. Please try again.</p>
        )}

        {successMsg && <p className="text-xs text-green-600">{successMsg}</p>}

        <button
          onClick={() => logWaste.mutate()}
          disabled={logWaste.isPending || !canSubmit}
          className="w-full bg-primary-800 hover:bg-primary-900 text-white text-sm font-semibold px-4 py-2 rounded-lg disabled:opacity-50"
        >
          {logWaste.isPending ? "Logging…" : "Log Waste"}
        </button>
      </div>
    </div>
  );
}
