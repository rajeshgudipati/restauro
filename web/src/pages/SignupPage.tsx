/**
 * SignupPage — public, no auth required.
 *
 * Flow:
 *   Step 0: Plan selection (3 cards matching mockup)
 *   Step 1: Chain / Brand details
 *   Step 2: First location details
 *   Step 3: Create owner account → POST /api/auth/signup → JWT stored
 *   Step 4: Done
 */

import { useState, type FormEvent } from "react";
import { useNavigate, Link } from "react-router-dom";
import { api } from "../lib/api";
import { storeTokens, decodePayload } from "../lib/auth";

// ── Plan data ─────────────────────────────────────────────────────────────────

type Plan = "starter" | "pro" | "enterprise";

const PLANS: {
  id: Plan;
  name: string;
  subtitle: string;
  price: string;
  priceNote: string;
  popular?: boolean;
  features: string[];
  cta: string;
  ctaStyle: "primary" | "outline";
}[] = [
  {
    id: "starter",
    name: "Starter",
    subtitle: "1 location",
    price: "$149",
    priceNote: "/mo",
    features: [
      "Odoo ERP core",
      "Menu & Recipe builder",
      "POS + KDS (1 device)",
      "Basic reports",
      "Email support",
    ],
    cta: "Get started",
    ctaStyle: "outline",
  },
  {
    id: "pro",
    name: "Pro",
    subtitle: "Up to 5 locations",
    price: "$349",
    priceNote: "/mo",
    popular: true,
    features: [
      "Everything in Starter",
      "AI recipe suggestions",
      "Financial dashboard + P&L",
      "Invoice OCR + payroll",
      "Review aggregation + NPS",
      "Reservations (OpenTable/Resy)",
      "Loyalty program",
      "Priority support",
    ],
    cta: "Start Pro trial",
    ctaStyle: "primary",
  },
  {
    id: "enterprise",
    name: "Enterprise",
    subtitle: "Unlimited locations",
    price: "Custom",
    priceNote: "",
    features: [
      "Everything in Pro",
      "Multi-brand / multi-chain",
      "Ask Restauro NL query",
      "Chain-level rollup reports",
      "Dedicated CSM",
      "SSO + custom RBAC",
      "SLA + pen test reports",
      "Custom integrations",
    ],
    cta: "Contact sales",
    ctaStyle: "outline",
  },
];

// ── Step indicator ────────────────────────────────────────────────────────────

const WIZARD_STEPS = ["Plan", "Chain Details", "Location", "Create Account", "Done"];

function WizardStepBar({ current }: { current: number }) {
  return (
    <div className="flex items-center gap-0 mb-8 overflow-x-auto pb-1">
      {WIZARD_STEPS.map((label, i) => (
        <div key={label} className="flex items-center flex-shrink-0">
          <div className="flex flex-col items-center">
            <div
              className={`w-8 h-8 rounded-full flex items-center justify-center text-sm font-bold transition-all
                ${i < current ? "bg-green-500 text-white" : i === current ? "bg-blue-600 text-white ring-4 ring-blue-600/20" : "bg-white/10 text-white/40 border border-white/20"}`}
            >
              {i < current ? "✓" : i + 1}
            </div>
            <span className={`text-[10px] mt-1 font-medium whitespace-nowrap
              ${i === current ? "text-white" : i < current ? "text-green-400" : "text-white/30"}`}>
              {label}
            </span>
          </div>
          {i < WIZARD_STEPS.length - 1 && (
            <div className={`h-0.5 w-8 md:w-14 mx-1 mb-5 ${i < current ? "bg-green-500" : "bg-white/10"}`} />
          )}
        </div>
      ))}
    </div>
  );
}

// ── Helpers ───────────────────────────────────────────────────────────────────

function slugify(s: string) {
  return s.toLowerCase().replace(/\s+/g, "-").replace(/[^a-z0-9-]/g, "").replace(/-+/g, "-").replace(/^-|-$/g, "");
}

function Field({
  label, hint, children,
}: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <div>
      <label className="block text-sm font-semibold text-white/80 mb-1">{label}</label>
      {children}
      {hint && <p className="text-xs text-white/40 mt-1">{hint}</p>}
    </div>
  );
}

function Input(props: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      {...props}
      className={`w-full bg-white/10 border border-white/20 rounded-lg px-3 py-2.5 text-white text-sm placeholder-white/30 focus:outline-none focus:border-blue-400 focus:bg-white/15 ${props.className ?? ""}`}
    />
  );
}

function Select(props: React.SelectHTMLAttributes<HTMLSelectElement> & { children: React.ReactNode }) {
  const { children, ...rest } = props;
  return (
    <select
      {...rest}
      className="w-full bg-white/10 border border-white/20 rounded-lg px-3 py-2.5 text-white text-sm focus:outline-none focus:border-blue-400 appearance-none"
    >
      {children}
    </select>
  );
}

// ── Step 0: Plan selection ────────────────────────────────────────────────────

function PlanSelection({ onSelect }: { onSelect: (plan: Plan) => void }) {
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 to-blue-900 flex flex-col items-center justify-center px-4 py-12">
      <div className="text-center mb-10">
        <div className="text-4xl font-black tracking-tight text-white mb-1">🍽️ Restauro</div>
        <h2 className="text-2xl font-bold text-white mt-3">Start your free 14-day trial</h2>
        <p className="text-white/60 text-sm mt-2">No credit card required. Cancel any time.</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 w-full max-w-5xl">
        {PLANS.map((plan) => (
          <div
            key={plan.id}
            className={`relative rounded-2xl p-8 flex flex-col transition-transform hover:-translate-y-1
              ${plan.popular
                ? "bg-blue-700/90 border-2 border-blue-400 shadow-xl shadow-blue-900/40"
                : "bg-white/10 border border-white/20"
              }`}
          >
            {plan.popular && (
              <div className="absolute -top-3 left-1/2 -translate-x-1/2">
                <span className="bg-blue-400 text-blue-900 text-xs font-black px-3 py-1 rounded-full uppercase tracking-wide">
                  Most Popular
                </span>
              </div>
            )}

            <div className="mb-6">
              <div className="text-xl font-bold text-white">{plan.name}</div>
              <div className="text-sm text-white/50 mt-0.5">{plan.subtitle}</div>
              <div className="mt-4">
                <span className="text-4xl font-black text-white">{plan.price}</span>
                {plan.priceNote && (
                  <span className="text-white/60 text-sm">{plan.priceNote}</span>
                )}
              </div>
            </div>

            <ul className="space-y-2 flex-1 mb-8">
              {plan.features.map((f) => (
                <li key={f} className="flex items-start gap-2 text-sm text-white/80">
                  <span className="text-green-400 mt-0.5 flex-shrink-0">✓</span>
                  {f}
                </li>
              ))}
            </ul>

            <button
              onClick={() => onSelect(plan.id)}
              className={`w-full py-3 rounded-xl font-semibold text-sm transition-colors
                ${plan.ctaStyle === "primary"
                  ? "bg-white text-blue-700 hover:bg-blue-50"
                  : "border border-white/40 text-white hover:bg-white/10"
                }`}
            >
              {plan.cta}
            </button>
          </div>
        ))}
      </div>

      <p className="text-white/30 text-xs mt-8">
        Already have an account?{" "}
        <Link to="/login" className="text-blue-400 hover:underline">Sign in</Link>
      </p>
    </div>
  );
}

// ── Step 1: Chain / Brand details ─────────────────────────────────────────────

const INDUSTRY_OPTIONS = [
  ["fast_casual", "Fast Casual"],
  ["fine_dining", "Fine Dining"],
  ["qsr", "QSR / Quick Service"],
  ["bar_grill", "Bar & Grill"],
  ["cafe", "Café / Bakery"],
  ["pizza", "Pizza"],
  ["casual_dining", "Casual Dining"],
  ["food_truck", "Food Truck"],
  ["other", "Other"],
];

interface ChainData {
  chain_name: string;
  chain_slug: string;
  industry_category: string;
  currency: string;
  seed_demo: boolean;
}

function ChainDetailsStep({
  data,
  onChange,
  onNext,
  onBack,
}: {
  data: ChainData;
  onChange: (d: ChainData) => void;
  onNext: () => void;
  onBack: () => void;
}) {
  const [error, setError] = useState("");

  const set = (field: keyof ChainData, value: string | boolean) =>
    onChange({ ...data, [field]: value });

  const handleNext = () => {
    if (!data.chain_name.trim()) { setError("Chain name is required."); return; }
    if (!data.chain_slug.trim()) { setError("Subdomain is required."); return; }
    if (/\s/.test(data.chain_slug)) { setError("Subdomain must not contain spaces."); return; }
    setError("");
    onNext();
  };

  return (
    <div className="space-y-5">
      <div className="text-xs font-bold text-white/40 uppercase tracking-widest mb-4">
        Step 2 of 5 — Chain / Brand Details
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Field label="Chain / Brand name *">
          <Input
            value={data.chain_name}
            placeholder="e.g. WEHOP"
            onChange={(e) => {
              const v = e.target.value;
              set("chain_name", v);
              if (!data.chain_slug || data.chain_slug === slugify(data.chain_name)) {
                set("chain_slug", slugify(v));
              }
            }}
          />
        </Field>

        <Field label="Subdomain *" hint={data.chain_slug ? `${data.chain_slug}.restauro.app` : undefined}>
          <div className="flex">
            <Input
              value={data.chain_slug}
              placeholder="wehop"
              className="rounded-r-none"
              onChange={(e) => set("chain_slug", e.target.value)}
            />
            <span className="bg-white/5 border border-l-0 border-white/20 px-3 py-2.5 text-white/40 text-sm rounded-r-lg whitespace-nowrap">
              .restauro.app
            </span>
          </div>
        </Field>

        <Field label="Primary currency">
          <Select value={data.currency} onChange={(e) => set("currency", e.target.value)}>
            <option value="USD">USD — US Dollar</option>
            <option value="EUR">EUR — Euro</option>
            <option value="GBP">GBP — British Pound</option>
            <option value="CAD">CAD — Canadian Dollar</option>
          </Select>
        </Field>

        <Field label="Industry category">
          <Select
            value={data.industry_category}
            onChange={(e) => set("industry_category", e.target.value)}
          >
            {INDUSTRY_OPTIONS.map(([v, l]) => (
              <option key={v} value={v}>{l}</option>
            ))}
          </Select>
        </Field>
      </div>

      <Field label="Upload brand logo">
        <div className="border-2 border-dashed border-white/20 rounded-xl p-6 text-center text-white/40 text-sm cursor-pointer hover:border-white/40 hover:text-white/60 transition-colors">
          📁 Drag & drop logo (PNG/SVG) or{" "}
          <span className="text-blue-400">browse files</span>
        </div>
      </Field>

      <label className="flex items-center gap-3 cursor-pointer">
        <input
          type="checkbox"
          checked={data.seed_demo}
          onChange={(e) => set("seed_demo", e.target.checked)}
          className="w-4 h-4 rounded accent-blue-500"
        />
        <span className="text-sm text-white/70">
          Load sample suppliers, ingredients, menu, and demo users{" "}
          <span className="text-white/40">(recommended for first-time setup)</span>
        </span>
      </label>

      {error && <p className="text-red-400 text-sm">{error}</p>}

      <div className="flex justify-between pt-2">
        <button onClick={onBack} className="px-5 py-2.5 border border-white/20 rounded-lg text-white/70 text-sm hover:bg-white/5">
          ← Back
        </button>
        <button
          onClick={handleNext}
          className="px-6 py-2.5 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-semibold"
        >
          Continue → Location Details
        </button>
      </div>
    </div>
  );
}

// ── Step 2: First location ────────────────────────────────────────────────────

const TZ_OPTIONS = [
  "America/New_York", "America/Chicago", "America/Denver",
  "America/Los_Angeles", "America/Phoenix", "America/Anchorage",
  "Pacific/Honolulu", "Europe/London", "Europe/Paris", "Asia/Tokyo",
];

interface LocationData {
  location_name: string;
  restaurant_slug: string;
  address: string;
  timezone: string;
  seating_capacity: number;
  same_as_chain: boolean;
}

function LocationStep({
  chainName,
  data,
  onChange,
  onNext,
  onBack,
}: {
  chainName: string;
  data: LocationData;
  onChange: (d: LocationData) => void;
  onNext: () => void;
  onBack: () => void;
}) {
  const [error, setError] = useState("");

  const set = <K extends keyof LocationData>(field: K, value: LocationData[K]) =>
    onChange({ ...data, [field]: value });

  const handleNext = () => {
    const name = data.same_as_chain ? chainName : data.location_name;
    if (!name.trim()) { setError("Location name is required."); return; }
    if (data.seating_capacity < 1) { setError("Seating capacity must be at least 1."); return; }
    setError("");
    onNext();
  };

  return (
    <div className="space-y-5">
      <div className="text-xs font-bold text-white/40 uppercase tracking-widest mb-4">
        Step 3 of 5 — First Location
      </div>

      <label className="flex items-center gap-3 cursor-pointer">
        <input
          type="checkbox"
          checked={data.same_as_chain}
          onChange={(e) => {
            set("same_as_chain", e.target.checked);
            if (e.target.checked) {
              set("location_name", chainName);
              set("restaurant_slug", slugify(chainName));
            }
          }}
          className="w-4 h-4 rounded accent-blue-500"
        />
        <span className="text-sm text-white/70">
          This is my only location — use the chain name as the location name
        </span>
      </label>

      {!data.same_as_chain && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Field label="Location name *">
            <Input
              value={data.location_name}
              placeholder="e.g. WEHOP Downtown"
              onChange={(e) => {
                set("location_name", e.target.value);
                set("restaurant_slug", slugify(e.target.value));
              }}
            />
          </Field>
          <Field label="Location slug">
            <Input
              value={data.restaurant_slug}
              onChange={(e) => set("restaurant_slug", e.target.value)}
            />
          </Field>
        </div>
      )}

      <Field label="Address">
        <textarea
          value={data.address}
          onChange={(e) => set("address", e.target.value)}
          rows={2}
          placeholder="123 Main St, City, State ZIP"
          className="w-full bg-white/10 border border-white/20 rounded-lg px-3 py-2.5 text-white text-sm placeholder-white/30 focus:outline-none focus:border-blue-400 resize-none"
        />
      </Field>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Field label="Timezone">
          <Select value={data.timezone} onChange={(e) => set("timezone", e.target.value)}>
            {TZ_OPTIONS.map((tz) => <option key={tz} value={tz}>{tz}</option>)}
          </Select>
        </Field>
        <Field label="Seating capacity" hint="Total indoor + outdoor seats. Drives serviceware calculations.">
          <Input
            type="number"
            min={1}
            value={data.seating_capacity}
            onChange={(e) => set("seating_capacity", Number(e.target.value))}
          />
        </Field>
      </div>

      {error && <p className="text-red-400 text-sm">{error}</p>}

      <div className="flex justify-between pt-2">
        <button onClick={onBack} className="px-5 py-2.5 border border-white/20 rounded-lg text-white/70 text-sm hover:bg-white/5">
          ← Back
        </button>
        <button
          onClick={handleNext}
          className="px-6 py-2.5 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-semibold"
        >
          Continue → Create Account
        </button>
      </div>
    </div>
  );
}

// ── Step 3: Create owner account ──────────────────────────────────────────────

interface OwnerData {
  owner_name: string;
  owner_email: string;
  owner_password: string;
  confirm_password: string;
}

function CreateAccountStep({
  plan,
  chainData,
  locationData,
  ownerData,
  onChange,
  onBack,
  onDone,
}: {
  plan: Plan;
  chainData: ChainData;
  locationData: LocationData;
  ownerData: OwnerData;
  onChange: (d: OwnerData) => void;
  onBack: () => void;
  onDone: (chainId: number, restaurantId: number) => void;
}) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const set = (field: keyof OwnerData, value: string) =>
    onChange({ ...ownerData, [field]: value });

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    if (!ownerData.owner_name.trim()) { setError("Full name is required."); return; }
    if (!ownerData.owner_email.trim()) { setError("Email is required."); return; }
    if (ownerData.owner_password.length < 8) {
      setError("Password must be at least 8 characters."); return;
    }
    if (ownerData.owner_password !== ownerData.confirm_password) {
      setError("Passwords do not match."); return;
    }

    const locName = locationData.same_as_chain ? chainData.chain_name : locationData.location_name;
    const locSlug = locationData.same_as_chain ? chainData.chain_slug : locationData.restaurant_slug;

    setLoading(true);
    try {
      const r = await api.post<{
        access_token: string;
        refresh_token: string;
        chain_id: number;
        restaurant_id: number;
      }>("/api/auth/signup", {
        plan,
        chain_name: chainData.chain_name,
        chain_slug: chainData.chain_slug,
        industry_category: chainData.industry_category,
        currency: chainData.currency,
        seed_demo: chainData.seed_demo,
        location_name: locName,
        restaurant_slug: locSlug,
        address: locationData.address,
        timezone: locationData.timezone,
        seating_capacity: locationData.seating_capacity,
        owner_name: ownerData.owner_name,
        owner_email: ownerData.owner_email,
        owner_password: ownerData.owner_password,
      });

      storeTokens(r.data.access_token, r.data.refresh_token);
      const payload = decodePayload(r.data.access_token);
      if (payload?.restaurant_id) {
        localStorage.setItem("restauro_restaurant_id", String(payload.restaurant_id));
      }
      onDone(r.data.chain_id, r.data.restaurant_id);
    } catch (err: unknown) {
      const e = err as { response?: { data?: { detail?: string } } };
      setError(e.response?.data?.detail ?? "Signup failed. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-5">
      <div className="text-xs font-bold text-white/40 uppercase tracking-widest mb-4">
        Step 4 of 5 — Create Your Account
      </div>

      <div className="bg-white/5 border border-white/10 rounded-xl p-4 text-sm space-y-1">
        <div className="text-white/50 text-xs uppercase tracking-wide font-semibold mb-2">Summary</div>
        <div className="flex justify-between text-white/80">
          <span>Chain</span><span className="font-medium text-white">{chainData.chain_name}</span>
        </div>
        <div className="flex justify-between text-white/80">
          <span>Subdomain</span>
          <span className="font-medium text-white font-mono">{chainData.chain_slug}.restauro.app</span>
        </div>
        <div className="flex justify-between text-white/80">
          <span>Plan</span>
          <span className="font-medium text-white capitalize">{plan}</span>
        </div>
        <div className="flex justify-between text-white/80">
          <span>First location</span>
          <span className="font-medium text-white">
            {locationData.same_as_chain ? chainData.chain_name : locationData.location_name}
          </span>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Field label="Full name *">
          <Input
            value={ownerData.owner_name}
            placeholder="Jane Smith"
            onChange={(e) => set("owner_name", e.target.value)}
            required
          />
        </Field>
        <Field label="Work email *">
          <Input
            type="email"
            value={ownerData.owner_email}
            placeholder="jane@wehop.com"
            onChange={(e) => set("owner_email", e.target.value)}
            required
          />
        </Field>
        <Field label="Password *" hint="At least 8 characters">
          <Input
            type="password"
            value={ownerData.owner_password}
            placeholder="••••••••"
            onChange={(e) => set("owner_password", e.target.value)}
            required
          />
        </Field>
        <Field label="Confirm password *">
          <Input
            type="password"
            value={ownerData.confirm_password}
            placeholder="••••••••"
            onChange={(e) => set("confirm_password", e.target.value)}
            required
          />
        </Field>
      </div>

      {error && <p className="text-red-400 text-sm">{error}</p>}

      <div className="flex justify-between pt-2">
        <button type="button" onClick={onBack}
          className="px-5 py-2.5 border border-white/20 rounded-lg text-white/70 text-sm hover:bg-white/5"
        >
          ← Back
        </button>
        <button
          type="submit"
          disabled={loading}
          className="px-8 py-2.5 bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white rounded-lg text-sm font-semibold"
        >
          {loading ? "Creating account…" : "Create account →"}
        </button>
      </div>
    </form>
  );
}

// ── Step 4: Done ──────────────────────────────────────────────────────────────

function DoneStep({ chainSlug, chainName }: { chainSlug: string; chainName: string }) {
  const navigate = useNavigate();
  return (
    <div className="text-center space-y-6 py-4">
      <div className="text-5xl">🎉</div>
      <div>
        <h2 className="text-2xl font-bold text-white mb-2">You're all set!</h2>
        <p className="text-white/60 text-sm">
          <strong className="text-white">{chainName}</strong> is live on Restauro.
        </p>
        <p className="text-blue-300 text-sm mt-1 font-mono">{chainSlug}.restauro.app</p>
      </div>

      <div className="grid grid-cols-3 gap-3 max-w-xs mx-auto">
        {[
          { icon: "🍽️", label: "Upload menu", path: "/menu/intake" },
          { icon: "🪑", label: "Set up tables", path: "/pos/floor-plan/editor" },
          { icon: "💵", label: "Open a shift", path: "/pos/shift" },
        ].map((s) => (
          <button
            key={s.path}
            onClick={() => navigate(s.path)}
            className="bg-white/10 border border-white/20 rounded-xl p-3 hover:bg-white/20 transition-colors"
          >
            <div className="text-2xl mb-1">{s.icon}</div>
            <div className="text-xs text-white/70">{s.label}</div>
          </button>
        ))}
      </div>

      <button
        onClick={() => navigate("/dashboard")}
        className="px-8 py-3 bg-blue-600 hover:bg-blue-500 text-white rounded-xl font-semibold"
      >
        Go to dashboard →
      </button>
    </div>
  );
}

// ── Wizard shell ──────────────────────────────────────────────────────────────

function Wizard({ initialPlan }: { initialPlan: Plan }) {
  const [step, setStep] = useState(1); // 1=chain, 2=location, 3=owner, 4=done
  const [chainSlug, setChainSlug] = useState("");
  const [chainName, setChainName] = useState("");

  const [chainData, setChainData] = useState<ChainData>({
    chain_name: "",
    chain_slug: "",
    industry_category: "fast_casual",
    currency: "USD",
    seed_demo: true,
  });

  const [locationData, setLocationData] = useState<LocationData>({
    location_name: "",
    restaurant_slug: "",
    address: "",
    timezone: "America/New_York",
    seating_capacity: 40,
    same_as_chain: true,
  });

  const [ownerData, setOwnerData] = useState<OwnerData>({
    owner_name: "",
    owner_email: "",
    owner_password: "",
    confirm_password: "",
  });

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 to-blue-900 flex flex-col items-center justify-center px-4 py-12">
      <div className="w-full max-w-2xl">
        <div className="mb-2 text-xs text-white/30 uppercase tracking-widest font-semibold">
          New Restaurant Setup
        </div>
        <h1 className="text-3xl font-black text-white mb-8">Set up your restaurant</h1>
        <p className="text-white/50 text-sm -mt-6 mb-8">
          Takes about 3 minutes. You can always edit these later.
        </p>

        <WizardStepBar current={step} />

        <div className="bg-slate-800/70 backdrop-blur border border-white/10 rounded-2xl p-8">
          {step === 1 && (
            <ChainDetailsStep
              data={chainData}
              onChange={setChainData}
              onNext={() => setStep(2)}
              onBack={() => setStep(0)}
            />
          )}
          {step === 2 && (
            <LocationStep
              chainName={chainData.chain_name}
              data={locationData}
              onChange={setLocationData}
              onNext={() => setStep(3)}
              onBack={() => setStep(1)}
            />
          )}
          {step === 3 && (
            <CreateAccountStep
              plan={initialPlan}
              chainData={chainData}
              locationData={locationData}
              ownerData={ownerData}
              onChange={setOwnerData}
              onBack={() => setStep(2)}
              onDone={(_, __) => {
                setChainSlug(chainData.chain_slug);
                setChainName(chainData.chain_name);
                setStep(4);
              }}
            />
          )}
          {step === 4 && (
            <DoneStep chainSlug={chainSlug} chainName={chainName} />
          )}
        </div>

        {step < 4 && (
          <p className="text-center text-white/30 text-xs mt-6">
            Already have an account?{" "}
            <Link to="/login" className="text-blue-400 hover:underline">Sign in</Link>
          </p>
        )}
      </div>
    </div>
  );
}

// ── Page root ─────────────────────────────────────────────────────────────────

export default function SignupPage() {
  const [plan, setPlan] = useState<Plan | null>(null);

  if (!plan) {
    return <PlanSelection onSelect={setPlan} />;
  }

  return <Wizard initialPlan={plan} />;
}
