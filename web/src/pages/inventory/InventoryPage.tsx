import { useQuery } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { useRestaurantId } from "../../hooks/useRestaurantId";

interface StockItem {
  ingredient_name: string;
  current_qty: number;
  unit: string;
  par_level: number;
  reorder_point: number;
  status: "ok" | "amber" | "red";
  last_updated: string | null;
}

const STATUS_BAR: Record<string, string> = {
  ok: "bg-green-500",
  amber: "bg-amber-400",
  red: "bg-red-500",
};

const STATUS_BADGE: Record<string, string> = {
  ok: "bg-green-100 text-green-700",
  amber: "bg-amber-100 text-amber-700",
  red: "bg-red-100 text-red-600",
};

export default function InventoryPage() {
  const restaurantId = useRestaurantId();

  const { data: items = [], isLoading } = useQuery<StockItem[]>({
    queryKey: ["inventory-live", restaurantId],
    queryFn: async () =>
      (await api.get<StockItem[]>(`/api/inventory/live?restaurant_id=${restaurantId}`)).data,
    refetchInterval: 30_000,
  });

  const parPct = (item: StockItem) => {
    if (!item.par_level) return 100;
    return Math.min(100, (item.current_qty / item.par_level) * 100);
  };

  return (
    <div className="p-6 max-w-4xl">
      <div className="mb-6">
        <h1 className="text-xl font-bold text-slate-900">Live Inventory</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Current stock per ingredient. Amber = below PAR, Red = below reorder point.
        </p>
      </div>

      {isLoading && <div className="text-slate-400 text-sm">Loading inventory…</div>}

      {!isLoading && items.length === 0 && (
        <div className="card text-center py-10 text-slate-400 text-sm">
          No stock levels recorded yet. Complete a receiving session to populate.
        </div>
      )}

      <div className="space-y-2">
        {items.map((item) => (
          <div key={item.ingredient_name} className="card">
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold text-slate-800">
                  {item.ingredient_name}
                </span>
                <span
                  className={`text-xs font-semibold px-2 py-0.5 rounded-full ${STATUS_BADGE[item.status]}`}
                >
                  {item.status.toUpperCase()}
                </span>
              </div>
              <span className="text-sm text-slate-700 font-medium">
                {item.current_qty.toFixed(2)} {item.unit}
              </span>
            </div>

            <div className="w-full bg-slate-100 rounded-full h-2 mb-1">
              <div
                className={`h-2 rounded-full transition-all ${STATUS_BAR[item.status]}`}
                style={{ width: `${parPct(item)}%` }}
              />
            </div>

            <div className="flex justify-between text-xs text-slate-400">
              <span>Reorder at {item.reorder_point.toFixed(1)}</span>
              <span>PAR {item.par_level.toFixed(1)} {item.unit}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
