import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";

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
  const { user, token } = useAuth();
  const navigate = useNavigate();
  const [deadlines, setDeadlines] = useState<Deadline[]>([]);
  const [loading, setLoading] = useState(true);

  const API = import.meta.env.VITE_API_URL ?? "http://localhost:18001";
  const rid = user?.restaurant_id ?? 1;
  const headers = { Authorization: `Bearer ${token}` };

  useEffect(() => {
    fetch(`${API}/api/tax/calendar?restaurant_id=${rid}`, { headers })
      .then((r) => r.json())
      .then((d) => setDeadlines(d.deadlines ?? []))
      .finally(() => setLoading(false));
  }, [rid]);

  const urgencyClass = (days: number) =>
    days < 0
      ? "border-red-700 bg-red-950/40"
      : days < 7
        ? "border-orange-600 bg-orange-950/40"
        : "border-gray-700 bg-surface";

  return (
    <div className="p-6 max-w-3xl mx-auto">
      <div className="flex items-center gap-3 mb-6">
        <button onClick={() => navigate(-1)} className="text-gray-400 hover:text-white">
          ←
        </button>
        <h1 className="text-2xl font-semibold text-white">Tax Calendar</h1>
      </div>

      {loading ? (
        <p className="text-gray-400">Loading…</p>
      ) : (
        <div className="space-y-3">
          {deadlines.map((d, i) => (
            <div
              key={d.id ?? i}
              className={`rounded-lg p-4 border ${urgencyClass(d.days_remaining)}`}
            >
              <div className="flex justify-between items-start">
                <div>
                  <p className="text-white font-semibold">
                    {d.jurisdiction} — Period ending {d.period_end}
                  </p>
                  <p className="text-gray-400 text-sm">Due {d.due_date}</p>
                  <p className="text-gray-300 text-sm mt-1">
                    Collected: ${d.collected_amount.toFixed(2)}
                  </p>
                </div>
                <div className="text-right">
                  <p
                    className={`text-2xl font-bold ${
                      d.days_remaining < 7 ? "text-orange-400" : "text-gray-300"
                    }`}
                  >
                    {d.days_remaining}
                  </p>
                  <p className="text-xs text-gray-500">days left</p>
                  {d.alert && (
                    <p className="text-orange-400 text-xs font-semibold mt-1">ALERT</p>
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
