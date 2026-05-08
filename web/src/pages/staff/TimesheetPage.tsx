import { useEffect, useState } from "react";
import { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";
import { useRestaurantId } from "../../hooks/useRestaurantId";

interface TimesheetEntry {
  id: number;
  staff_id: number;
  staff_name: string;
  clock_in: string | null;
  clock_out: string | null;
  break_minutes: number;
  total_hours: number | null;
  week_start: string;
  approved_by: number | null;
  locked: boolean;
}

function hrs(h: number | null) {
  if (h == null) return "—";
  return h.toFixed(2) + "h";
}

function fmt(iso: string | null) {
  if (!iso) return "—";
  return new Date(iso).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

export default function TimesheetPage() {
  const rid = useRestaurantId();
  const [entries, setEntries] = useState<TimesheetEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [approving, setApproving] = useState<number | null>(null);
  const [weekStart, setWeekStart] = useState("");

  function load() {
    setLoading(true);
    const qs = new URLSearchParams({ restaurant_id: String(rid) });
    if (weekStart) qs.set("week_start", weekStart);
    api
      .get<{ entries: TimesheetEntry[] }>(`/api/timesheets?${qs}`)
      .then((r) => setEntries(r.data.entries))
      .catch(console.error)
      .finally(() => setLoading(false));
  }

  useEffect(() => {
    if (rid) load();
  }, [rid, weekStart]);

  async function approve(entryId: number) {
    setApproving(entryId);
    try {
      await api.post(`/api/timesheets/${entryId}/approve?restaurant_id=${rid}`);
      load();
    } catch (e: unknown) {
      const msg =
        (e as { response?: { data?: { detail?: string } } })?.response?.data
          ?.detail ?? "Approval failed";
      alert(msg);
    } finally {
      setApproving(null);
    }
  }

  // Group entries by week_start + staff
  const grouped = entries.reduce<Record<string, TimesheetEntry[]>>((acc, e) => {
    const key = `${e.week_start}__${e.staff_id}`;
    if (!acc[key]) acc[key] = [];
    acc[key].push(e);
    return acc;
  }, {});

  const groupKeys = Object.keys(grouped).sort().reverse();

  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      <TopBar breadcrumb="Timesheets" />
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {/* Filters */}
        <div className="flex items-center gap-4">
          <div>
            <label className="text-xs font-semibold text-slate-500 uppercase tracking-wider block mb-1">
              Week starting
            </label>
            <input
              type="date"
              value={weekStart}
              onChange={(e) => setWeekStart(e.target.value)}
              className="border border-slate-200 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
            />
          </div>
          {weekStart && (
            <button
              onClick={() => setWeekStart("")}
              className="mt-5 text-xs text-slate-500 underline"
            >
              Clear (show pending)
            </button>
          )}
        </div>

        {loading ? (
          <div className="text-slate-400 text-sm">Loading…</div>
        ) : groupKeys.length === 0 ? (
          <div className="bg-white rounded-2xl border border-slate-100 p-8 text-center">
            <p className="text-slate-400">No pending timesheets</p>
          </div>
        ) : (
          groupKeys.map((key) => {
            const rows = grouped[key];
            const first = rows[0];
            const totalHours = rows.reduce(
              (s, r) => s + (r.total_hours ?? 0),
              0
            );
            const isLocked = rows.every((r) => r.locked);
            const firstUnlocked = rows.find((r) => !r.locked);

            return (
              <div
                key={key}
                className="bg-white rounded-2xl border border-slate-100 shadow-sm overflow-hidden"
              >
                <div className="flex items-center justify-between px-5 py-3 border-b border-slate-100 bg-slate-50">
                  <div>
                    <span className="font-semibold text-slate-800">
                      {first.staff_name}
                    </span>
                    <span className="text-slate-400 text-xs ml-3">
                      Week of {first.week_start}
                    </span>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="text-sm font-semibold text-slate-700">
                      {totalHours.toFixed(2)}h total
                    </span>
                    {isLocked ? (
                      <span className="text-xs bg-emerald-100 text-emerald-700 px-2 py-0.5 rounded-full font-semibold">
                        Approved
                      </span>
                    ) : (
                      firstUnlocked && (
                        <button
                          disabled={approving === firstUnlocked.id}
                          onClick={() => approve(firstUnlocked.id)}
                          className="text-xs bg-primary-600 text-white px-3 py-1 rounded-lg hover:bg-primary-700 disabled:opacity-50 font-semibold"
                        >
                          {approving === firstUnlocked.id
                            ? "Approving…"
                            : "Approve week"}
                        </button>
                      )
                    )}
                  </div>
                </div>

                <table className="w-full text-sm">
                  <thead>
                    <tr className="text-xs text-slate-400 uppercase tracking-wider border-b border-slate-100">
                      <th className="px-5 py-2 text-left">Clock in</th>
                      <th className="px-5 py-2 text-left">Clock out</th>
                      <th className="px-5 py-2 text-right">Break</th>
                      <th className="px-5 py-2 text-right">Hours</th>
                      <th className="px-5 py-2 text-center">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r) => (
                      <tr
                        key={r.id}
                        className="border-b border-slate-50 last:border-0 hover:bg-slate-50/50"
                      >
                        <td className="px-5 py-2.5 text-slate-700">
                          {fmt(r.clock_in)}
                        </td>
                        <td className="px-5 py-2.5 text-slate-700">
                          {fmt(r.clock_out)}
                        </td>
                        <td className="px-5 py-2.5 text-right text-slate-500">
                          {r.break_minutes}m
                        </td>
                        <td className="px-5 py-2.5 text-right font-semibold text-slate-800">
                          {hrs(r.total_hours)}
                        </td>
                        <td className="px-5 py-2.5 text-center">
                          {r.locked ? (
                            <span className="text-xs text-emerald-600 font-semibold">
                              ✓
                            </span>
                          ) : r.clock_out ? (
                            <span className="text-xs text-amber-600 font-semibold">
                              Pending
                            </span>
                          ) : (
                            <span className="text-xs text-blue-500 font-semibold">
                              Active
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
