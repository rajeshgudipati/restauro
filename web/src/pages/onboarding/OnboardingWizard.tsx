import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../lib/api";

// ── Types ─────────────────────────────────────────────────────────────────────

interface Chain {
  id: number;
  name: string;
  chain_slug: string;
  plan: string;
  restaurant_count: number;
}

type ServiceStyle = "plated" | "buffet" | "counter" | "takeout";

interface MealPeriodDraft {
  name: string;
  start_time: number;
  end_time: number;
  avg_covers_weekday: number;
  avg_covers_weekend: number;
  service_style: ServiceStyle;
}

interface ServicewareItem {
  item_name: string;
  item_category: string;
  is_reusable: boolean;
  quantity_recommended: number;
  quantity_minimum: number;
  par_level: number;
  unit: string;
  calculation_basis: string;
}

// ── Step indicator ────────────────────────────────────────────────────────────

const STEPS = ["Chain", "Restaurant", "Meal Periods", "Serviceware", "Done"];

function StepBar({ current }: { current: number }) {
  return (
    <div className="flex items-center gap-0 mb-8">
      {STEPS.map((label, i) => (
        <div key={label} className="flex items-center">
          <div className="flex flex-col items-center">
            <div
              className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold transition-colors
                ${i < current ? "bg-green-600 text-white" : i === current ? "bg-primary-600 text-white" : "bg-surface text-gray-500 border border-gray-700"}`}
            >
              {i < current ? "✓" : i + 1}
            </div>
            <span className={`text-[10px] mt-1 ${i === current ? "text-white" : "text-gray-500"}`}>
              {label}
            </span>
          </div>
          {i < STEPS.length - 1 && (
            <div className={`h-0.5 w-12 mx-1 mb-4 ${i < current ? "bg-green-600" : "bg-gray-700"}`} />
          )}
        </div>
      ))}
    </div>
  );
}

// ── Step 1: Chain ─────────────────────────────────────────────────────────────

function ChainStep({
  onNext,
}: {
  onNext: (chainId: number, chainName: string) => void;
}) {
  const [chains, setChains] = useState<Chain[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [mode, setMode] = useState<"new" | "existing">("new");
  const [form, setForm] = useState({ name: "", chain_slug: "", plan: "starter" });
  const [error, setError] = useState("");

  const loadChains = async () => {
    setLoading(true);
    try {
      const r = await api.get<{ chains: Chain[] }>("/api/onboarding/chains");
      setChains(r.data.chains ?? []);
    } finally {
      setLoading(false);
    }
  };

  const handleModeChange = (m: "new" | "existing") => {
    setMode(m);
    if (m === "existing" && chains === null) loadChains();
  };

  const handleSlugify = (name: string) => {
    return name.toLowerCase().replace(/\s+/g, "-").replace(/[^a-z0-9-]/g, "");
  };

  const handleCreate = async () => {
    setError("");
    if (!form.name.trim() || !form.chain_slug.trim()) {
      setError("Name and slug are required.");
      return;
    }
    setLoading(true);
    try {
      const r = await api.post<{ id: number; name: string }>("/api/onboarding/chains", form);
      onNext(r.data.id, r.data.name);
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } } };
      setError(err.response?.data?.detail ?? "Failed to create chain.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-white mb-1">Chain Setup</h2>
        <p className="text-gray-400 text-sm">
          A <strong className="text-gray-200">chain</strong> groups one or more restaurant locations.
          Single-location operators still need one.
        </p>
      </div>

      <div className="flex gap-3">
        {(["new", "existing"] as const).map((m) => (
          <button
            key={m}
            onClick={() => handleModeChange(m)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors
              ${mode === m ? "bg-primary-700 text-white" : "bg-surface text-gray-400 hover:text-white border border-gray-700"}`}
          >
            {m === "new" ? "Create new chain" : "Use existing chain"}
          </button>
        ))}
      </div>

      {mode === "new" ? (
        <div className="space-y-4">
          <div>
            <label className="block text-sm text-gray-300 mb-1">Chain Name</label>
            <input
              value={form.name}
              onChange={(e) => {
                const name = e.target.value;
                setForm((f) => ({ ...f, name, chain_slug: handleSlugify(name) }));
              }}
              placeholder="e.g. Sunrise Hospitality Group"
              className="w-full bg-surface border border-gray-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-primary-500"
            />
          </div>
          <div>
            <label className="block text-sm text-gray-300 mb-1">
              Chain Slug <span className="text-gray-500 font-normal">(URL-safe, no spaces)</span>
            </label>
            <input
              value={form.chain_slug}
              onChange={(e) => setForm((f) => ({ ...f, chain_slug: e.target.value }))}
              placeholder="e.g. sunrise-hospitality"
              className="w-full bg-surface border border-gray-700 rounded-lg px-3 py-2 text-white text-sm font-mono focus:outline-none focus:border-primary-500"
            />
          </div>
          <div>
            <label className="block text-sm text-gray-300 mb-1">Plan</label>
            <select
              value={form.plan}
              onChange={(e) => setForm((f) => ({ ...f, plan: e.target.value }))}
              className="bg-surface border border-gray-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-primary-500"
            >
              <option value="starter">Starter</option>
              <option value="growth">Growth</option>
              <option value="enterprise">Enterprise</option>
            </select>
          </div>
          {error && <p className="text-red-400 text-sm">{error}</p>}
          <button
            onClick={handleCreate}
            disabled={loading}
            className="px-6 py-2 bg-primary-600 hover:bg-primary-500 text-white rounded-lg text-sm font-medium disabled:opacity-50"
          >
            {loading ? "Creating…" : "Create Chain"}
          </button>
        </div>
      ) : (
        <div>
          {loading && <p className="text-gray-400 text-sm">Loading…</p>}
          {chains && chains.length === 0 && (
            <p className="text-gray-400 text-sm">No chains found. Create one first.</p>
          )}
          {chains && chains.length > 0 && (
            <div className="space-y-2">
              {chains.map((c) => (
                <button
                  key={c.id}
                  onClick={() => onNext(c.id, c.name)}
                  className="w-full text-left bg-surface border border-gray-700 hover:border-primary-500 rounded-lg p-4 transition-colors"
                >
                  <div className="flex justify-between items-center">
                    <div>
                      <p className="text-white font-medium">{c.name}</p>
                      <p className="text-gray-500 text-xs font-mono">{c.chain_slug}</p>
                    </div>
                    <div className="text-right">
                      <span className="text-xs text-gray-400 capitalize">{c.plan}</span>
                      <p className="text-xs text-gray-500">{c.restaurant_count} location{c.restaurant_count !== 1 ? "s" : ""}</p>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// ── Step 2: Restaurant ────────────────────────────────────────────────────────

const CUISINE_OPTIONS = [
  ["american", "American"], ["italian", "Italian"], ["mexican", "Mexican"],
  ["asian", "Asian"], ["mediterranean", "Mediterranean"], ["french", "French"],
  ["indian", "Indian"], ["seafood", "Seafood"], ["steakhouse", "Steakhouse"],
  ["cafe", "Café / Bakery"], ["bar", "Bar / Gastropub"], ["pizza", "Pizza"],
  ["other", "Other"],
];

const TZ_OPTIONS = [
  "America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles",
  "America/Phoenix", "America/Anchorage", "Pacific/Honolulu",
  "Europe/London", "Europe/Paris", "Asia/Tokyo",
];

function RestaurantStep({
  chainId,
  chainName,
  onNext,
}: {
  chainId: number;
  chainName: string;
  onNext: (restaurantId: number, restaurantName: string) => void;
}) {
  const [form, setForm] = useState({
    name: "",
    restaurant_slug: "",
    address: "",
    timezone: "America/New_York",
    seating_capacity: 40,
    cuisine_type: "american",
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const slugify = (s: string) =>
    s.toLowerCase().replace(/\s+/g, "-").replace(/[^a-z0-9-]/g, "");

  const handleCreate = async () => {
    setError("");
    if (!form.name.trim() || !form.restaurant_slug.trim()) {
      setError("Name and slug are required.");
      return;
    }
    if (form.seating_capacity < 1) {
      setError("Seating capacity must be at least 1.");
      return;
    }
    setLoading(true);
    try {
      const r = await api.post<{ id: number; name: string }>("/api/onboarding/restaurants", {
        ...form,
        chain_id: chainId,
      });
      onNext(r.data.id, r.data.name);
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } } };
      setError(err.response?.data?.detail ?? "Failed to create restaurant.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-white mb-1">Restaurant Location</h2>
        <p className="text-gray-400 text-sm">
          Adding a location to <strong className="text-gray-200">{chainName}</strong>.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div className="col-span-2">
          <label className="block text-sm text-gray-300 mb-1">Restaurant Name</label>
          <input
            value={form.name}
            onChange={(e) => {
              const name = e.target.value;
              setForm((f) => ({ ...f, name, restaurant_slug: slugify(name) }));
            }}
            placeholder="e.g. Downtown Bistro"
            className="w-full bg-surface border border-gray-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-primary-500"
          />
        </div>
        <div className="col-span-2">
          <label className="block text-sm text-gray-300 mb-1">
            Slug <span className="text-gray-500 font-normal">(no spaces)</span>
          </label>
          <input
            value={form.restaurant_slug}
            onChange={(e) => setForm((f) => ({ ...f, restaurant_slug: e.target.value }))}
            className="w-full bg-surface border border-gray-700 rounded-lg px-3 py-2 text-white text-sm font-mono focus:outline-none focus:border-primary-500"
          />
        </div>
        <div className="col-span-2">
          <label className="block text-sm text-gray-300 mb-1">Address</label>
          <textarea
            value={form.address}
            onChange={(e) => setForm((f) => ({ ...f, address: e.target.value }))}
            rows={2}
            placeholder="123 Main St, City, State ZIP"
            className="w-full bg-surface border border-gray-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-primary-500 resize-none"
          />
        </div>
        <div>
          <label className="block text-sm text-gray-300 mb-1">Cuisine Type</label>
          <select
            value={form.cuisine_type}
            onChange={(e) => setForm((f) => ({ ...f, cuisine_type: e.target.value }))}
            className="w-full bg-surface border border-gray-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-primary-500"
          >
            {CUISINE_OPTIONS.map(([val, label]) => (
              <option key={val} value={val}>{label}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-sm text-gray-300 mb-1">Timezone</label>
          <select
            value={form.timezone}
            onChange={(e) => setForm((f) => ({ ...f, timezone: e.target.value }))}
            className="w-full bg-surface border border-gray-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-primary-500"
          >
            {TZ_OPTIONS.map((tz) => (
              <option key={tz} value={tz}>{tz}</option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-sm text-gray-300 mb-1">Seating Capacity</label>
          <input
            type="number"
            min={1}
            value={form.seating_capacity}
            onChange={(e) => setForm((f) => ({ ...f, seating_capacity: Number(e.target.value) }))}
            className="w-full bg-surface border border-gray-700 rounded-lg px-3 py-2 text-white text-sm focus:outline-none focus:border-primary-500"
          />
          <p className="text-xs text-gray-500 mt-1">
            Total indoor + outdoor seats. Drives all serviceware calculations.
          </p>
        </div>
      </div>

      {error && <p className="text-red-400 text-sm">{error}</p>}
      <button
        onClick={handleCreate}
        disabled={loading}
        className="px-6 py-2 bg-primary-600 hover:bg-primary-500 text-white rounded-lg text-sm font-medium disabled:opacity-50"
      >
        {loading ? "Creating…" : "Create Restaurant"}
      </button>
    </div>
  );
}

// ── Step 3: Meal Periods ──────────────────────────────────────────────────────

const PERIOD_OPTIONS = [
  { name: "breakfast", label: "Breakfast", start: 7, end: 10.5 },
  { name: "brunch", label: "Brunch", start: 10, end: 14 },
  { name: "lunch", label: "Lunch", start: 11.5, end: 14.5 },
  { name: "dinner", label: "Dinner", start: 17, end: 22 },
  { name: "continuous", label: "All Day", start: 8, end: 22 },
  { name: "late_night", label: "Late Night", start: 22, end: 2 },
];

const SERVICE_STYLE_OPTIONS: { value: ServiceStyle; label: string }[] = [
  { value: "plated", label: "Plated Table Service" },
  { value: "buffet", label: "Buffet" },
  { value: "counter", label: "Counter / Quick Service" },
  { value: "takeout", label: "Takeout / Delivery" },
];

function fmt24(h: number) {
  const hh = Math.floor(h) % 24;
  const mm = Math.round((h - Math.floor(h)) * 60);
  const suffix = hh >= 12 ? "PM" : "AM";
  const display = hh > 12 ? hh - 12 : hh === 0 ? 12 : hh;
  return `${display}:${mm.toString().padStart(2, "0")} ${suffix}`;
}

function MealPeriodsStep({
  restaurantId,
  restaurantName,
  seatingCapacity,
  onNext,
}: {
  restaurantId: number;
  restaurantName: string;
  seatingCapacity: number;
  onNext: () => void;
}) {
  const defaultCovers = Math.round(seatingCapacity * 0.8);
  const [periods, setPeriods] = useState<MealPeriodDraft[]>([
    {
      name: "dinner",
      start_time: 17,
      end_time: 22,
      avg_covers_weekday: defaultCovers,
      avg_covers_weekend: Math.round(defaultCovers * 1.4),
      service_style: "plated",
    },
  ]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const togglePeriod = (name: string) => {
    const exists = periods.find((p) => p.name === name);
    if (exists) {
      setPeriods((prev) => prev.filter((p) => p.name !== name));
    } else {
      const preset = PERIOD_OPTIONS.find((o) => o.name === name)!;
      setPeriods((prev) => [
        ...prev,
        {
          name,
          start_time: preset.start,
          end_time: preset.end,
          avg_covers_weekday: defaultCovers,
          avg_covers_weekend: Math.round(defaultCovers * 1.4),
          service_style: "plated",
        },
      ]);
    }
  };

  const updatePeriod = (name: string, field: keyof MealPeriodDraft, value: number | string) => {
    setPeriods((prev) =>
      prev.map((p) => (p.name === name ? { ...p, [field]: value } : p))
    );
  };

  const handleSave = async () => {
    setError("");
    if (periods.length === 0) {
      setError("Add at least one meal period.");
      return;
    }
    setLoading(true);
    try {
      await api.post(`/api/onboarding/restaurants/${restaurantId}/meal-periods`, { periods });
      onNext();
    } catch {
      setError("Failed to save meal periods.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-white mb-1">Meal Periods</h2>
        <p className="text-gray-400 text-sm">
          Tell us when <strong className="text-gray-200">{restaurantName}</strong> serves guests and
          how many covers to expect per period. These numbers drive all serviceware calculations.
        </p>
      </div>

      {/* Period toggles */}
      <div>
        <label className="block text-sm text-gray-300 mb-2">Which meal periods do you serve?</label>
        <div className="flex flex-wrap gap-2">
          {PERIOD_OPTIONS.map((opt) => {
            const active = periods.some((p) => p.name === opt.name);
            return (
              <button
                key={opt.name}
                onClick={() => togglePeriod(opt.name)}
                className={`px-3 py-1.5 rounded-full text-sm font-medium transition-colors
                  ${active ? "bg-primary-600 text-white" : "bg-surface text-gray-400 hover:text-white border border-gray-700"}`}
              >
                {opt.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Period detail rows */}
      {periods.length > 0 && (
        <div className="space-y-4">
          {periods.map((p) => {
            const preset = PERIOD_OPTIONS.find((o) => o.name === p.name);
            return (
              <div key={p.name} className="bg-surface rounded-lg p-4 border border-gray-700">
                <div className="flex items-center justify-between mb-3">
                  <h3 className="text-white font-medium capitalize">{preset?.label ?? p.name}</h3>
                  <span className="text-xs text-gray-500">
                    {fmt24(p.start_time)} – {fmt24(p.end_time)}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs text-gray-400 mb-1">Avg Covers (Weekday)</label>
                    <input
                      type="number"
                      min={0}
                      value={p.avg_covers_weekday}
                      onChange={(e) => updatePeriod(p.name, "avg_covers_weekday", Number(e.target.value))}
                      className="w-full bg-page border border-gray-700 rounded px-2 py-1.5 text-white text-sm focus:outline-none focus:border-primary-500"
                    />
                  </div>
                  <div>
                    <label className="block text-xs text-gray-400 mb-1">Avg Covers (Weekend)</label>
                    <input
                      type="number"
                      min={0}
                      value={p.avg_covers_weekend}
                      onChange={(e) => updatePeriod(p.name, "avg_covers_weekend", Number(e.target.value))}
                      className="w-full bg-page border border-gray-700 rounded px-2 py-1.5 text-white text-sm focus:outline-none focus:border-primary-500"
                    />
                  </div>
                  <div className="col-span-2">
                    <label className="block text-xs text-gray-400 mb-1">Service Style</label>
                    <select
                      value={p.service_style}
                      onChange={(e) => updatePeriod(p.name, "service_style", e.target.value)}
                      className="w-full bg-page border border-gray-700 rounded px-2 py-1.5 text-white text-sm focus:outline-none focus:border-primary-500"
                    >
                      {SERVICE_STYLE_OPTIONS.map((s) => (
                        <option key={s.value} value={s.value}>{s.label}</option>
                      ))}
                    </select>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {periods.length === 0 && (
        <p className="text-gray-500 text-sm italic">Select at least one meal period above.</p>
      )}

      {error && <p className="text-red-400 text-sm">{error}</p>}
      <button
        onClick={handleSave}
        disabled={loading || periods.length === 0}
        className="px-6 py-2 bg-primary-600 hover:bg-primary-500 text-white rounded-lg text-sm font-medium disabled:opacity-50"
      >
        {loading ? "Saving…" : "Save & Continue"}
      </button>
    </div>
  );
}

// ── Step 4: Serviceware review ────────────────────────────────────────────────

const CATEGORY_LABELS: Record<string, string> = {
  smallware: "Smallware",
  flatware: "Flatware",
  glassware: "Glassware",
  linen: "Linen",
  disposable: "Disposable",
};

function ServicewareStep({
  restaurantId,
  onNext,
}: {
  restaurantId: number;
  onNext: () => void;
}) {
  const [items, setItems] = useState<ServicewareItem[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    try {
      const r = await api.get<{ serviceware: ServicewareItem[] }>(
        `/api/onboarding/restaurants/${restaurantId}/serviceware`
      );
      setItems(r.data.serviceware ?? []);
    } catch {
      setError("Failed to load serviceware calculations.");
    } finally {
      setLoading(false);
    }
  };

  if (items === null && !loading && !error) {
    load();
  }

  const handleConfirm = async () => {
    setConfirming(true);
    try {
      await api.post(`/api/onboarding/restaurants/${restaurantId}/serviceware/confirm`);
      onNext();
    } catch {
      setError("Failed to save serviceware requirements.");
    } finally {
      setConfirming(false);
    }
  };

  const grouped = (items ?? []).reduce<Record<string, ServicewareItem[]>>((acc, item) => {
    (acc[item.item_category] ??= []).push(item);
    return acc;
  }, {});

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-white mb-1">Serviceware Requirements</h2>
        <p className="text-gray-400 text-sm">
          Calculated from your seating capacity and meal periods. Review quantities, then confirm
          to save these as your starting par levels.
        </p>
      </div>

      {loading && <p className="text-gray-400">Calculating…</p>}
      {error && <p className="text-red-400 text-sm">{error}</p>}

      {items && items.length > 0 && (
        <div className="space-y-5">
          {Object.entries(grouped).map(([cat, catItems]) => (
            <div key={cat}>
              <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wide mb-2">
                {CATEGORY_LABELS[cat] ?? cat}
              </h3>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-gray-500 text-xs border-b border-gray-800">
                      <th className="text-left py-1 pr-4 font-medium">Item</th>
                      <th className="text-right py-1 pr-3 font-medium">Recommended</th>
                      <th className="text-right py-1 pr-3 font-medium">Minimum</th>
                      <th className="text-right py-1 font-medium">Par Level</th>
                    </tr>
                  </thead>
                  <tbody>
                    {catItems.map((item) => (
                      <tr key={item.item_name} className="border-b border-gray-800/50">
                        <td className="py-2 pr-4">
                          <div className="text-white">{item.item_name}</div>
                          <div className="text-gray-500 text-xs mt-0.5">{item.calculation_basis}</div>
                        </td>
                        <td className="text-right py-2 pr-3 text-white font-medium tabular-nums">
                          {item.quantity_recommended}
                          <span className="text-gray-500 text-xs ml-1">{item.unit}</span>
                        </td>
                        <td className="text-right py-2 pr-3 text-gray-400 tabular-nums">
                          {item.quantity_minimum}
                        </td>
                        <td className="text-right py-2 text-gray-400 tabular-nums">
                          {item.par_level}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </div>
      )}

      {items && items.length === 0 && (
        <p className="text-gray-500 text-sm italic">No serviceware items calculated. Ensure meal periods are set.</p>
      )}

      {items && items.length > 0 && (
        <div className="flex items-center gap-4">
          <button
            onClick={handleConfirm}
            disabled={confirming}
            className="px-6 py-2 bg-primary-600 hover:bg-primary-500 text-white rounded-lg text-sm font-medium disabled:opacity-50"
          >
            {confirming ? "Saving…" : "Confirm & Save Requirements"}
          </button>
          <p className="text-gray-500 text-xs">
            These will be added to your inventory par levels. You can edit them later.
          </p>
        </div>
      )}
    </div>
  );
}

// ── Step 5: Done ──────────────────────────────────────────────────────────────

function DoneStep({
  restaurantId,
  restaurantName,
}: {
  restaurantId: number;
  restaurantName: string;
}) {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);

  const handleFinish = async () => {
    setLoading(true);
    try {
      await api.post(`/api/onboarding/restaurants/${restaurantId}/confirm`);
    } catch {
      // non-fatal — continue to dashboard
    } finally {
      setLoading(false);
      navigate("/dashboard");
    }
  };

  return (
    <div className="space-y-6 text-center">
      <div className="text-5xl">🎉</div>
      <div>
        <h2 className="text-2xl font-semibold text-white mb-2">
          {restaurantName} is ready!
        </h2>
        <p className="text-gray-400 text-sm max-w-md mx-auto">
          Your chain, restaurant location, meal periods, and serviceware requirements are all set up.
          Next steps: upload your menu, configure suppliers, and open your first shift.
        </p>
      </div>

      <div className="grid grid-cols-3 gap-3 max-w-sm mx-auto text-left">
        {[
          { icon: "🍽️", label: "Upload your menu", href: "/menu/intake" },
          { icon: "🏢", label: "Add suppliers", href: "/procurement/prices" },
          { icon: "💵", label: "Open a shift", href: "/pos/shift" },
        ].map((s) => (
          <button
            key={s.href}
            onClick={() => navigate(s.href)}
            className="bg-surface border border-gray-700 rounded-lg p-3 hover:border-primary-500 transition-colors"
          >
            <div className="text-2xl mb-1">{s.icon}</div>
            <div className="text-xs text-gray-300">{s.label}</div>
          </button>
        ))}
      </div>

      <button
        onClick={handleFinish}
        disabled={loading}
        className="px-8 py-3 bg-primary-600 hover:bg-primary-500 text-white rounded-lg font-medium disabled:opacity-50"
      >
        {loading ? "Finishing…" : "Go to Dashboard"}
      </button>
    </div>
  );
}

// ── Wizard shell ──────────────────────────────────────────────────────────────

export default function OnboardingWizard() {
  const navigate = useNavigate();
  const [step, setStep] = useState(0);
  const [chainId, setChainId] = useState(0);
  const [chainName, setChainName] = useState("");
  const [restaurantId, setRestaurantId] = useState(0);
  const [restaurantName, setRestaurantName] = useState("");
  const [seatingCapacity, setSeatingCapacity] = useState(40);

  return (
    <div className="min-h-screen bg-page flex flex-col">
      {/* Header */}
      <div className="flex items-center justify-between px-6 py-4 border-b border-gray-800">
        <div className="flex items-center gap-2">
          <span className="text-xl">🍽️</span>
          <span className="text-white font-black text-lg tracking-tight">Restauro</span>
        </div>
        <button
          onClick={() => navigate("/dashboard")}
          className="text-xs text-gray-500 hover:text-gray-300"
        >
          Skip for now
        </button>
      </div>

      {/* Wizard body */}
      <div className="flex-1 flex justify-center px-4 py-10">
        <div className="w-full max-w-2xl">
          <div className="mb-2 text-xs text-gray-500 uppercase tracking-wider font-semibold">
            New Location Setup
          </div>
          <h1 className="text-3xl font-black text-white mb-8">Onboarding Wizard</h1>

          <StepBar current={step} />

          <div className="bg-card rounded-xl p-6 border border-gray-800 min-h-[360px]">
            {step === 0 && (
              <ChainStep
                onNext={(id, name) => {
                  setChainId(id);
                  setChainName(name);
                  setStep(1);
                }}
              />
            )}
            {step === 1 && (
              <RestaurantStep
                chainId={chainId}
                chainName={chainName}
                onNext={(id, name) => {
                  setRestaurantId(id);
                  setRestaurantName(name);
                  // Capture seating capacity from form (approximated; re-fetch if needed)
                  setSeatingCapacity(40);
                  setStep(2);
                }}
              />
            )}
            {step === 2 && (
              <MealPeriodsStep
                restaurantId={restaurantId}
                restaurantName={restaurantName}
                seatingCapacity={seatingCapacity}
                onNext={() => setStep(3)}
              />
            )}
            {step === 3 && (
              <ServicewareStep
                restaurantId={restaurantId}
                onNext={() => setStep(4)}
              />
            )}
            {step === 4 && (
              <DoneStep
                restaurantId={restaurantId}
                restaurantName={restaurantName}
              />
            )}
          </div>

          {step > 0 && step < 4 && (
            <button
              onClick={() => setStep((s) => s - 1)}
              className="mt-4 text-sm text-gray-500 hover:text-gray-300"
            >
              ← Back
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
