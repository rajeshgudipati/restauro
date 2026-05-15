import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../../lib/api";
import { useAuth } from "../../hooks/useAuth";

// ── Types ─────────────────────────────────────────────────────────────────────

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

const STEPS = ["Location Details", "Meal Periods", "Serviceware", "Done"];

// ── Step bar (matches Menu Intake style) ─────────────────────────────────────

function StepBar({ current }: { current: number }) {
  return (
    <div className="flex items-center gap-1 bg-white border border-slate-200 rounded-xl px-5 py-3">
      {STEPS.map((label, i) => (
        <div key={label} className="flex items-center gap-1">
          {i > 0 && <div className="w-6 h-px bg-slate-200 mx-1" />}
          <div
            className={
              i < current
                ? "step-bar-step done"
                : i === current
                  ? "step-bar-step active"
                  : "step-bar-step"
            }
          >
            <span className="w-5 h-5 rounded-full border-2 flex items-center justify-center text-[10px] font-bold shrink-0 border-current">
              {i < current ? "✓" : i + 1}
            </span>
            <span className="text-xs whitespace-nowrap">{label}</span>
          </div>
        </div>
      ))}
    </div>
  );
}

// ── Shared field helpers ──────────────────────────────────────────────────────

function FieldLabel({ children }: { children: React.ReactNode }) {
  return (
    <label className="block text-xs font-semibold text-slate-700 mb-1.5">
      {children}
    </label>
  );
}

const inputCls =
  "w-full border border-slate-300 rounded-lg px-3 py-2 text-sm text-slate-900 placeholder-slate-400 focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent bg-white";

// ── Step 1: Location Details ──────────────────────────────────────────────────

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

function LocationDetailsStep({
  chainId,
  chainName,
  onNext,
}: {
  chainId: number;
  chainName: string;
  onNext: (restaurantId: number, restaurantName: string, seating: number) => void;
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
    if (!form.name.trim()) { setError("Restaurant name is required."); return; }
    if (form.seating_capacity < 1) { setError("Seating capacity must be at least 1."); return; }
    setLoading(true);
    try {
      const r = await api.post<{ id: number; name: string }>("/api/onboarding/restaurants", {
        ...form,
        chain_id: chainId,
      });
      onNext(r.data.id, r.data.name, form.seating_capacity);
    } catch (e: unknown) {
      const err = e as { response?: { data?: { detail?: string } } };
      setError(err.response?.data?.detail ?? "Failed to create restaurant.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <p className="text-slate-500 text-sm mb-5">
        Adding a new location to{" "}
        <span className="font-semibold text-slate-800">{chainName || "your chain"}</span>.
      </p>

      <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
        <div className="grid grid-cols-2 gap-4">
          <div>
            <FieldLabel>Restaurant name *</FieldLabel>
            <input
              value={form.name}
              onChange={(e) => {
                const name = e.target.value;
                setForm((f) => ({ ...f, name, restaurant_slug: slugify(name) }));
              }}
              placeholder="e.g. Downtown Bistro"
              className={inputCls}
            />
          </div>
          <div>
            <FieldLabel>URL slug</FieldLabel>
            <input
              value={form.restaurant_slug}
              onChange={(e) => setForm((f) => ({ ...f, restaurant_slug: e.target.value }))}
              className={`${inputCls} font-mono`}
              placeholder="downtown-bistro"
            />
          </div>
        </div>

        <div>
          <FieldLabel>Address</FieldLabel>
          <input
            value={form.address}
            onChange={(e) => setForm((f) => ({ ...f, address: e.target.value }))}
            placeholder="123 Main St, City, State ZIP"
            className={inputCls}
          />
        </div>

        <div className="grid grid-cols-3 gap-4">
          <div>
            <FieldLabel>Cuisine type</FieldLabel>
            <select
              value={form.cuisine_type}
              onChange={(e) => setForm((f) => ({ ...f, cuisine_type: e.target.value }))}
              className={inputCls}
            >
              {CUISINE_OPTIONS.map(([val, label]) => (
                <option key={val} value={val}>{label}</option>
              ))}
            </select>
          </div>
          <div>
            <FieldLabel>Timezone</FieldLabel>
            <select
              value={form.timezone}
              onChange={(e) => setForm((f) => ({ ...f, timezone: e.target.value }))}
              className={inputCls}
            >
              {TZ_OPTIONS.map((tz) => <option key={tz} value={tz}>{tz}</option>)}
            </select>
          </div>
          <div>
            <FieldLabel>Seating capacity *</FieldLabel>
            <input
              type="number"
              min={1}
              value={form.seating_capacity}
              onChange={(e) => setForm((f) => ({ ...f, seating_capacity: Number(e.target.value) }))}
              className={inputCls}
            />
            <p className="text-xs text-slate-400 mt-1">Drives serviceware calculations</p>
          </div>
        </div>
      </div>

      {error && (
        <div className="mt-3 bg-danger-lt text-danger text-sm rounded-lg px-4 py-2.5">
          {error}
        </div>
      )}

      <div className="flex justify-end mt-5">
        <button
          onClick={handleCreate}
          disabled={loading}
          className="bg-primary-800 hover:bg-primary-900 disabled:opacity-60 text-white font-semibold px-6 py-2.5 rounded-lg text-sm transition-colors"
        >
          {loading ? "Creating…" : "Create Location →"}
        </button>
      </div>
    </div>
  );
}

// ── Step 2: Meal Periods ──────────────────────────────────────────────────────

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
  onBack,
}: {
  restaurantId: number;
  restaurantName: string;
  seatingCapacity: number;
  onNext: () => void;
  onBack?: () => void;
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

  const updatePeriod = (name: string, field: keyof MealPeriodDraft, value: number | string) =>
    setPeriods((prev) => prev.map((p) => (p.name === name ? { ...p, [field]: value } : p)));

  const handleSave = async () => {
    setError("");
    if (periods.length === 0) { setError("Select at least one meal period."); return; }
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
    <div>
      <p className="text-slate-500 text-sm mb-5">
        When does{" "}
        <span className="font-semibold text-slate-800">{restaurantName}</span> serve guests?
        These numbers drive all serviceware calculations.
      </p>

      <div className="bg-white border border-slate-200 rounded-xl p-5 space-y-5">
        <div>
          <div className="font-semibold text-slate-700 text-sm mb-3">Which meal periods do you serve?</div>
          <div className="flex flex-wrap gap-2">
            {PERIOD_OPTIONS.map((opt) => {
              const active = periods.some((p) => p.name === opt.name);
              return (
                <button
                  key={opt.name}
                  onClick={() => togglePeriod(opt.name)}
                  className={`px-3 py-1.5 rounded-lg border-2 text-sm font-medium transition-colors
                    ${active
                      ? "border-primary-500 bg-primary-lt text-primary-700"
                      : "border-slate-200 bg-white text-slate-500 hover:border-primary-300"}`}
                >
                  {opt.label}
                </button>
              );
            })}
          </div>
        </div>

        {periods.length > 0 && (
          <div className="space-y-3">
            <div className="font-semibold text-slate-700 text-sm">Configure each period</div>
            {periods.map((p) => {
              const preset = PERIOD_OPTIONS.find((o) => o.name === p.name);
              return (
                <div key={p.name} className="border border-slate-200 rounded-lg px-4 py-3 bg-slate-50">
                  <div className="flex items-center justify-between mb-3">
                    <span className="font-semibold text-slate-800 text-sm">{preset?.label ?? p.name}</span>
                    <span className="text-xs text-slate-400">{fmt24(p.start_time)} – {fmt24(p.end_time)}</span>
                  </div>
                  <div className="grid grid-cols-3 gap-3">
                    <div>
                      <FieldLabel>Avg covers (weekday)</FieldLabel>
                      <input
                        type="number" min={0} value={p.avg_covers_weekday}
                        onChange={(e) => updatePeriod(p.name, "avg_covers_weekday", Number(e.target.value))}
                        className={inputCls}
                      />
                    </div>
                    <div>
                      <FieldLabel>Avg covers (weekend)</FieldLabel>
                      <input
                        type="number" min={0} value={p.avg_covers_weekend}
                        onChange={(e) => updatePeriod(p.name, "avg_covers_weekend", Number(e.target.value))}
                        className={inputCls}
                      />
                    </div>
                    <div>
                      <FieldLabel>Service style</FieldLabel>
                      <select
                        value={p.service_style}
                        onChange={(e) => updatePeriod(p.name, "service_style", e.target.value)}
                        className={inputCls}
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
          <p className="text-slate-400 text-sm italic">Select at least one meal period above.</p>
        )}
      </div>

      {error && (
        <div className="mt-3 bg-danger-lt text-danger text-sm rounded-lg px-4 py-2.5">
          {error}
        </div>
      )}

      <div className="flex justify-between mt-5">
        {onBack ? (
          <button onClick={onBack} className="text-sm text-slate-500 hover:text-slate-700 transition-colors">
            ← Back
          </button>
        ) : <div />}
        <button
          onClick={handleSave}
          disabled={loading || periods.length === 0}
          className="bg-primary-800 hover:bg-primary-900 disabled:opacity-60 text-white font-semibold px-6 py-2.5 rounded-lg text-sm transition-colors"
        >
          {loading ? "Saving…" : "Save & Continue →"}
        </button>
      </div>
    </div>
  );
}

// ── Step 3: Serviceware ───────────────────────────────────────────────────────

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
  onBack,
}: {
  restaurantId: number;
  onNext: () => void;
  onBack: () => void;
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

  if (items === null && !loading && !error) load();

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
    <div>
      <p className="text-slate-500 text-sm mb-5">
        Calculated from your seating capacity and meal periods. Review and confirm to set as starting par levels.
      </p>

      {loading && <p className="text-slate-400 text-sm">Calculating…</p>}
      {error && (
        <div className="bg-danger-lt text-danger text-sm rounded-lg px-4 py-2.5">{error}</div>
      )}

      {items && items.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-xl overflow-hidden">
          {Object.entries(grouped).map(([cat, catItems], gi) => (
            <div key={cat} className={gi > 0 ? "border-t border-slate-100" : ""}>
              <div className="px-5 py-2 bg-slate-50 border-b border-slate-100">
                <span className="text-xs font-bold text-slate-500 uppercase tracking-widest">
                  {CATEGORY_LABELS[cat] ?? cat}
                </span>
              </div>
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-slate-400 text-xs border-b border-slate-100">
                    <th className="text-left px-5 py-2 font-medium">Item</th>
                    <th className="text-right px-4 py-2 font-medium">Recommended</th>
                    <th className="text-right px-4 py-2 font-medium">Minimum</th>
                    <th className="text-right px-5 py-2 font-medium">Par Level</th>
                  </tr>
                </thead>
                <tbody>
                  {catItems.map((item) => (
                    <tr key={item.item_name} className="border-b border-slate-50 last:border-0">
                      <td className="px-5 py-2.5">
                        <div className="text-slate-800 font-medium">{item.item_name}</div>
                        <div className="text-slate-400 text-xs">{item.calculation_basis}</div>
                      </td>
                      <td className="px-4 py-2.5 text-right text-slate-800 font-semibold tabular-nums">
                        {item.quantity_recommended}
                        <span className="text-slate-400 text-xs ml-1">{item.unit}</span>
                      </td>
                      <td className="px-4 py-2.5 text-right text-slate-500 tabular-nums">{item.quantity_minimum}</td>
                      <td className="px-5 py-2.5 text-right text-slate-500 tabular-nums">{item.par_level}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
        </div>
      )}

      {items && items.length === 0 && (
        <p className="text-slate-400 text-sm italic">No serviceware calculated — ensure meal periods are saved.</p>
      )}

      {items && items.length > 0 && (
        <div className="flex justify-between mt-5">
          <button onClick={onBack} className="text-sm text-slate-500 hover:text-slate-700 transition-colors">
            ← Back
          </button>
          <button
            onClick={handleConfirm}
            disabled={confirming}
            className="bg-primary-800 hover:bg-primary-900 disabled:opacity-60 text-white font-semibold px-6 py-2.5 rounded-lg text-sm transition-colors"
          >
            {confirming ? "Saving…" : "Confirm Par Levels →"}
          </button>
        </div>
      )}
    </div>
  );
}

// ── Step 4: Done ──────────────────────────────────────────────────────────────

function DoneStep({ restaurantId, restaurantName }: { restaurantId: number; restaurantName: string }) {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);

  const handleFinish = async () => {
    setLoading(true);
    try {
      await api.post(`/api/onboarding/restaurants/${restaurantId}/confirm`);
    } catch {
      // non-fatal
    } finally {
      setLoading(false);
      navigate("/");
    }
  };

  return (
    <div className="text-center py-8 space-y-6">
      <div className="text-5xl">🎉</div>
      <div>
        <h2 className="text-2xl font-bold text-slate-900 mb-2">{restaurantName} is ready!</h2>
        <p className="text-slate-500 text-sm max-w-md mx-auto">
          Location, meal periods, and serviceware par levels are all set up.
          Next: upload your menu, add suppliers, and open your first shift.
        </p>
      </div>

      <div className="grid grid-cols-3 gap-3 max-w-xs mx-auto">
        {[
          { icon: "🍽️", label: "Upload menu", href: "/menu/intake" },
          { icon: "🏢", label: "Add suppliers", href: "/procurement/prices" },
          { icon: "💵", label: "Open a shift", href: "/pos/shift" },
        ].map((s) => (
          <button
            key={s.href}
            onClick={() => navigate(s.href)}
            className="flex items-center gap-3 w-full text-left px-4 py-3 rounded-xl border-2 border-slate-200 bg-white hover:border-primary-300 transition-colors"
          >
            <span className="text-2xl shrink-0">{s.icon}</span>
            <span className="text-xs font-semibold text-slate-700">{s.label}</span>
          </button>
        ))}
      </div>

      <button
        onClick={handleFinish}
        disabled={loading}
        className="bg-primary-800 hover:bg-primary-900 disabled:opacity-60 text-white font-semibold px-8 py-3 rounded-xl text-sm transition-colors"
      >
        {loading ? "Finishing…" : "Back to All Locations →"}
      </button>
    </div>
  );
}

// ── Page shell ────────────────────────────────────────────────────────────────

export default function OnboardingWizard() {
  const { user } = useAuth();
  const [searchParams] = useSearchParams();

  // When launched from the chain dashboard for an existing restaurant
  // (e.g. /onboarding?restaurant_id=500&name=eatout&seating=40), skip step 0.
  const existingRestaurantId = Number(searchParams.get("restaurant_id") ?? 0);
  const existingName = searchParams.get("name") ?? "";
  const existingSeating = Number(searchParams.get("seating") ?? 40);
  const configuringExisting = existingRestaurantId > 0;

  const [step, setStep] = useState(configuringExisting ? 1 : 0);
  const [restaurantId, setRestaurantId] = useState(existingRestaurantId);
  const [restaurantName, setRestaurantName] = useState(existingName);
  const [seatingCapacity, setSeatingCapacity] = useState(existingSeating);

  const chainId = user?.chain_id ?? 0;
  const chainName = localStorage.getItem("restauro_chain_name") ?? "";

  // Step bar should not count step 0 when configuring an existing restaurant
  const visibleStep = configuringExisting ? step - 1 : step;
  const visibleSteps = configuringExisting ? STEPS.slice(1) : STEPS;

  return (
    <div className="max-w-4xl mx-auto px-6 py-8">
      <div className="flex items-start justify-between mb-6">
        <div>
          <h1 className="text-2xl font-black text-slate-900">
            {configuringExisting ? `⚙️ Configure ${existingName}` : "🏗️ Add a Location"}
          </h1>
          <p className="text-slate-500 text-sm mt-1">
            {configuringExisting
              ? "Set up meal periods and serviceware par levels for this location."
              : "Set up a new restaurant location, configure meal periods, and review serviceware requirements."}
          </p>
        </div>
        <span className="badge-blue">Step {visibleStep + 1} of {visibleSteps.length}</span>
      </div>

      <StepBar current={visibleStep} />

      <div className="mt-6">
        {step === 0 && (
          <LocationDetailsStep
            chainId={chainId}
            chainName={chainName}
            onNext={(id, name, seating) => {
              setRestaurantId(id);
              setRestaurantName(name);
              setSeatingCapacity(seating);
              setStep(1);
            }}
          />
        )}
        {step === 1 && (
          <MealPeriodsStep
            restaurantId={restaurantId}
            restaurantName={restaurantName}
            seatingCapacity={seatingCapacity}
            onNext={() => setStep(2)}
            onBack={configuringExisting ? undefined : () => setStep(0)}
          />
        )}
        {step === 2 && (
          <ServicewareStep
            restaurantId={restaurantId}
            onNext={() => setStep(3)}
            onBack={() => setStep(1)}
          />
        )}
        {step === 3 && (
          <DoneStep restaurantId={restaurantId} restaurantName={restaurantName} />
        )}
      </div>
    </div>
  );
}
