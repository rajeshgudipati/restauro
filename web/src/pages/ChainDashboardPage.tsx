import { useState, useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../hooks/useAuth";
import { api } from "../lib/api";

interface Restaurant {
  id: number;
  name: string;
  slug: string;
  address: string;
  seating_capacity: number;
  onboarding_status: string;
  timezone: string;
}

interface Chain {
  id: number;
  name: string;
  chain_slug: string;
  subdomain: string;
  plan: string;
  location_count: number;
  location_limit: number | null;
  can_add_location: boolean;
  logo_url: string | null;
}

const STATUS_LABEL: Record<string, string> = {
  draft: "Setup incomplete",
  meal_periods: "Meal periods needed",
  serviceware: "Serviceware review",
  complete: "Active",
};

const STATUS_COLOR: Record<string, string> = {
  draft: "text-amber-400 bg-amber-400/10",
  meal_periods: "text-amber-400 bg-amber-400/10",
  serviceware: "text-blue-400 bg-blue-400/10",
  complete: "text-green-400 bg-green-400/10",
};

export default function ChainDashboardPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [chain, setChain] = useState<Chain | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [erpLoading, setErpLoading] = useState(false);

  async function openErp() {
    setErpLoading(true);
    try {
      const resp = await api.get<{
        odoo_url: string;
        db: string;
        chain_id: number | null;
      }>("/api/me/odoo-session");
      const { odoo_url, db, chain_id } = resp.data;
      // Opens Odoo login page with DB pre-selected. The owner logs in with
      // the same email/password used at Restauro signup.
      const next = chain_id
        ? `/web#action=restauro_core.action_restauro_chain&id=${chain_id}&view_type=form`
        : `/web#action=restauro_core.action_restauro_chain&view_type=list`;
      window.open(
        `${odoo_url}/web/login?db=${encodeURIComponent(db)}&redirect=${encodeURIComponent(next)}`,
        "_blank",
        "noopener,noreferrer"
      );
    } catch {
      // ERP not reachable — silently ignore; Odoo is optional
    } finally {
      setErpLoading(false);
    }
  }

  useEffect(() => {
    Promise.all([
      api.get<{ restaurants: Restaurant[] }>("/api/restaurants"),
      api.get<{ chain: Chain | null }>("/api/chain"),
    ])
      .then(([rResp, cResp]) => {
        setRestaurants(rResp.data.restaurants);
        setChain(cResp.data.chain);
        if (cResp.data.chain) {
          localStorage.setItem("restauro_chain_name", cResp.data.chain.name);
        }
      })
      .catch(() => setError("Failed to load your restaurants."))
      .finally(() => setLoading(false));
  }, []);

  function enterRestaurant(r: Restaurant) {
    if (r.onboarding_status !== "complete") {
      navigate(
        `/onboarding?restaurant_id=${r.id}&name=${encodeURIComponent(r.name)}&seating=${r.seating_capacity}`
      );
      return;
    }
    localStorage.setItem("restauro_restaurant_id", String(r.id));
    localStorage.setItem("restauro_restaurant_name", r.name);
    navigate("/dashboard");
  }

  function handleLogout() {
    logout();
    navigate("/login");
  }

  return (
    <div className="min-h-screen bg-slate-950 text-white">
      <header className="border-b border-white/10 px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="text-2xl">🍽️</span>
          <div>
            <div className="font-black text-lg tracking-tight">
              {chain?.name ?? "Restauro"}
            </div>
            {chain && (
              <div className="text-xs text-slate-400 font-mono">
                {chain.subdomain}.restauro.app
              </div>
            )}
          </div>
        </div>
        <div className="flex items-center gap-4">
          {chain && (
            <span className="text-xs text-slate-400 capitalize bg-white/5 border border-white/10 px-2 py-1 rounded-full">
              {chain.plan} plan
            </span>
          )}
          <div className="text-sm text-slate-300">{user?.name}</div>
          <button
            onClick={openErp}
            disabled={erpLoading}
            className="text-xs text-slate-400 hover:text-white border border-white/15 hover:border-white/30 px-3 py-1.5 rounded-lg transition-colors disabled:opacity-50"
            title="Open Odoo ERP in a new tab"
          >
            {erpLoading ? "Opening…" : "⚙️ Open ERP"}
          </button>
          <button
            onClick={handleLogout}
            className="text-xs text-slate-500 hover:text-slate-300 transition-colors"
          >
            Sign out
          </button>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-6 py-10">
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-2xl font-bold">Your Locations</h1>
            <p className="text-slate-400 text-sm mt-1">
              {chain
                ? `${chain.location_count} of ${chain.location_limit ?? "unlimited"} locations used`
                : "Click a tile to enter a restaurant"}
            </p>
          </div>
          {chain?.can_add_location && (
            <button
              onClick={() => navigate("/onboarding")}
              className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-sm font-semibold transition-colors"
            >
              + Add Location
            </button>
          )}
          {chain && !chain.can_add_location && (
            <div className="text-xs text-amber-400 bg-amber-400/10 border border-amber-400/20 rounded-lg px-3 py-2">
              Plan limit reached — upgrade to add more locations
            </div>
          )}
        </div>

        {loading && <div className="text-slate-400 text-sm">Loading…</div>}
        {error && (
          <div className="text-red-400 bg-red-400/10 border border-red-400/20 rounded-lg px-4 py-3 text-sm">
            {error}
          </div>
        )}

        {!loading && !error && restaurants.length === 0 && (
          <div className="text-center py-20">
            <div className="text-5xl mb-4">🏗️</div>
            <h2 className="text-xl font-semibold mb-2">No locations yet</h2>
            <p className="text-slate-400 text-sm mb-6">
              Add your first restaurant location to get started.
            </p>
            <button
              onClick={() => navigate("/onboarding")}
              className="px-6 py-3 bg-blue-600 hover:bg-blue-500 text-white rounded-lg font-semibold"
            >
              Add your first location
            </button>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {restaurants.map((r) => (
            <button
              key={r.id}
              onClick={() => enterRestaurant(r)}
              className="text-left bg-white/5 hover:bg-white/10 border border-white/10 hover:border-white/25 rounded-2xl p-6 transition-all group"
            >
              <div className="flex items-start justify-between mb-4">
                <div className="w-10 h-10 rounded-xl bg-blue-600/20 border border-blue-500/30 flex items-center justify-center text-lg">
                  🍽️
                </div>
                <span
                  className={`text-[11px] font-semibold px-2 py-0.5 rounded-full ${
                    STATUS_COLOR[r.onboarding_status] ?? "text-slate-400 bg-white/5"
                  }`}
                >
                  {STATUS_LABEL[r.onboarding_status] ?? r.onboarding_status}
                </span>
              </div>
              <h3 className="font-bold text-white text-base mb-1 group-hover:text-blue-300 transition-colors">
                {r.name}
              </h3>
              {r.address && (
                <p className="text-slate-400 text-xs mb-3 leading-relaxed">{r.address}</p>
              )}
              <div className="flex items-center gap-4 text-xs text-slate-500">
                <span>🪑 {r.seating_capacity} seats</span>
                <span>{r.timezone.split("/").pop()?.replace("_", " ")}</span>
              </div>
              <div className="mt-4 text-xs text-blue-400 opacity-0 group-hover:opacity-100 transition-opacity font-semibold">
                {r.onboarding_status === "complete" ? "Enter restaurant →" : "Configure →"}
              </div>
            </button>
          ))}
        </div>
      </main>
    </div>
  );
}
