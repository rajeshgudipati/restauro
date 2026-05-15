import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { useRestaurantId } from "../../hooks/useRestaurantId";

interface Deadline {
  id?: number;
  jurisdiction: string;
  period_end: string;
  due_date: string;
  days_remaining: number;
  collected_amount: number;
  alert: boolean;
}

export default function TaxCalendarPage() {
  const rid = useRestaurantId();
  const [deadlines, setDeadlines] = useState<Deadline[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!rid) return;
    api
      .get<{ deadlines: Deadline[] }>(`/api/tax/calendar?restaurant_id=${rid}`)
      .then((r) => setDeadlines(r.data.deadlines ?? []))
      .finally(() => setLoading(false));
  }, [rid]);

  const cardClass = (days: number) =>
    days < 0
      ? "border-red-300 bg-red-50"
      : days < 7
        ? "border-amber-300 bg-amber-50"
        : "bg-white border-slate-200";

  return (
    <div className="p-6 max-w-3xl mx-auto">
      <h1 className="text-2xl font-bold text-slate-900 mb-1">Tax Calendar</h1>
      <p className="text-sm text-slate-500 mb-6">Upcoming tax deadlines and filing obligations.</p>

      {loading ? (
        <p className="text-slate-400 text-sm">Loading…</p>
      ) : deadlines.length === 0 ? (
        <p className="text-slate-400 text-sm">No upcoming tax deadlines.</p>
      ) : (
        <div className="space-y-3">
          {deadlines.map((d, i) => (
            <div
              key={d.id ?? i}
              className={`rounded-xl p-4 border ${cardClass(d.days_remaining)}`}
            >
              <div className="flex justify-between items-start">
                <div>
                  <p className="text-slate-900 font-semibold">
                    {d.jurisdiction} — Period ending {d.period_end}
                  </p>
                  <p className="text-slate-500 text-sm">Due {d.due_date}</p>
                  <p className="text-slate-600 text-sm mt-1">
                    Collected: ${d.collected_amount.toFixed(2)}
                  </p>
                </div>
                <div className="text-right">
                  <p
                    className={`text-2xl font-bold tabular-nums ${
                      d.days_remaining < 0
                        ? "text-red-600"
                        : d.days_remaining < 7
                          ? "text-amber-600"
                          : "text-slate-700"
                    }`}
                  >
                    {d.days_remaining}
                  </p>
                  <p className="text-xs text-slate-400">days left</p>
                  {d.alert && (
                    <p className="text-amber-600 text-xs font-bold mt-1 uppercase tracking-wide">Alert</p>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
