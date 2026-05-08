import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";
import { useRestaurantId } from "../../hooks/useRestaurantId";

interface Table {
  id: number;
  label: string;
  seats: number;
  section: string;
  status: string;
  current_order_id: number | null;
}

interface FloorPlan {
  restaurant_id: number;
  tables: Table[];
}

const STATUS_COLOR: Record<string, string> = {
  open: "bg-emerald-100 border-emerald-400 text-emerald-800",
  seated: "bg-blue-100 border-blue-400 text-blue-800",
  ordered: "bg-amber-100 border-amber-400 text-amber-800",
  in_prep: "bg-orange-100 border-orange-400 text-orange-800",
  ready: "bg-purple-100 border-purple-500 text-purple-800",
  bill_requested: "bg-rose-100 border-rose-400 text-rose-800",
  dirty: "bg-slate-200 border-slate-400 text-slate-600",
};

export default function FloorPlanPage() {
  const rid = useRestaurantId();
  const navigate = useNavigate();

  const [plan, setPlan] = useState<FloorPlan | null>(null);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);

  async function load() {
    try {
      const res = await api.get<FloorPlan>(`/api/floor-plans/${rid}`);
      setPlan(res.data);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
    const iv = setInterval(load, 15_000);
    return () => clearInterval(iv);
  }, [rid]);

  async function openOrder(table: Table) {
    if (table.current_order_id) {
      navigate(`/pos/orders/${table.current_order_id}`);
      return;
    }
    setCreating(true);
    try {
      const res = await api.post<{ id: number }>("/api/orders", {
        restaurant_id: rid,
        table_id: table.id,
      });
      navigate(`/pos/orders/${res.data.id}`);
    } finally {
      setCreating(false);
    }
  }

  const sections = Array.from(new Set(plan?.tables.map((t) => t.section) ?? []));

  return (
    <>
      <TopBar breadcrumb="POS / Floor Plan" />
      <div className="flex-1 overflow-y-auto bg-surf p-4">
        {loading && !plan && (
          <p className="text-slate-400 text-center mt-8">Loading…</p>
        )}

        {plan && sections.length === 0 && (
          <p className="text-slate-400 text-center mt-8">
            No tables configured. Ask the manager to set up the floor plan.
          </p>
        )}

        {sections.map((section) => (
          <div key={section} className="mb-6">
            <h2 className="text-xs font-bold uppercase tracking-widest text-slate-500 mb-2">
              {section}
            </h2>
            <div className="grid grid-cols-3 sm:grid-cols-4 lg:grid-cols-6 gap-3">
              {plan!.tables
                .filter((t) => t.section === section)
                .map((table) => (
                  <button
                    key={table.id}
                    onClick={() => openOrder(table)}
                    disabled={creating}
                    className={`border-2 rounded-xl p-3 text-left transition-all hover:shadow-md active:scale-95 ${
                      STATUS_COLOR[table.status] ?? STATUS_COLOR.open
                    }`}
                  >
                    <div className="font-black text-lg leading-none">
                      {table.label}
                    </div>
                    <div className="text-xs mt-1">{table.seats} seats</div>
                    <div className="text-[10px] mt-1 capitalize font-medium">
                      {table.status.replace("_", " ")}
                    </div>
                  </button>
                ))}
            </div>
          </div>
        ))}

        <div className="mt-4 flex gap-3">
          <button
            onClick={() => navigate("/pos/shift")}
            className="text-xs text-slate-500 underline"
          >
            Manage Shift
          </button>
          <button
            onClick={() => navigate("/pos/kitchen")}
            className="text-xs text-slate-500 underline"
          >
            Kitchen Display
          </button>
        </div>
      </div>
    </>
  );
}
