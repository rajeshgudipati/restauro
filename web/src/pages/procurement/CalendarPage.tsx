import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../../lib/api";

interface CalendarEntry {
  id: number;
  menu_version_id: number;
  version_name: string;
  starts_on: string;
  ends_on: string;
  calendar_type: "regular" | "weekend" | "holiday" | "special_event";
  applies_to_days: number[] | null;
  priority: number;
}

interface MenuVersion {
  id: number;
  name: string;
  status: string;
}

const TYPE_LABELS: Record<string, string> = {
  regular: "Regular",
  weekend: "Weekend",
  holiday: "Holiday",
  special_event: "Special Event",
};

const TYPE_COLORS: Record<string, string> = {
  regular: "bg-slate-100 text-slate-700",
  weekend: "bg-blue-100 text-blue-700",
  holiday: "bg-red-100 text-red-700",
  special_event: "bg-purple-100 text-purple-700",
};

export default function CalendarPage() {
  const qc = useQueryClient();
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    menu_version_id: "",
    starts_on: "",
    ends_on: "",
    calendar_type: "regular",
    priority: "10",
  });

  const { data: entries = [], isLoading } = useQuery<CalendarEntry[]>({
    queryKey: ["menu-calendar"],
    queryFn: async () => (await api.get<CalendarEntry[]>("/api/menu/calendar")).data,
  });

  const { data: versions = [] } = useQuery<MenuVersion[]>({
    queryKey: ["menu-versions"],
    queryFn: async () => (await api.get<MenuVersion[]>("/api/menu/versions")).data,
  });

  const createEntry = useMutation({
    mutationFn: () =>
      api.post("/api/menu/calendar", {
        menu_version_id: Number(form.menu_version_id),
        starts_on: form.starts_on,
        ends_on: form.ends_on,
        calendar_type: form.calendar_type,
        priority: Number(form.priority),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["menu-calendar"] });
      setShowForm(false);
      setForm({ menu_version_id: "", starts_on: "", ends_on: "", calendar_type: "regular", priority: "10" });
    },
  });

  const deleteEntry = useMutation({
    mutationFn: (id: number) => api.delete(`/api/menu/calendar/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["menu-calendar"] }),
  });

  return (
    <div className="p-6 max-w-4xl">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Menu Calendar</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Assign menu versions to date ranges. Higher priority wins when entries overlap.
          </p>
        </div>
        <button
          onClick={() => setShowForm(true)}
          className="bg-primary-800 hover:bg-primary-900 text-white text-sm font-semibold px-4 py-2 rounded-lg"
        >
          + Add Entry
        </button>
      </div>

      {showForm && (
        <div className="card mb-6">
          <h2 className="font-semibold text-slate-800 mb-4">New Calendar Entry</h2>
          <div className="grid grid-cols-2 gap-4">
            <div className="col-span-2">
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Menu Version
              </label>
              <select
                value={form.menu_version_id}
                onChange={(e) => setForm((f) => ({ ...f, menu_version_id: e.target.value }))}
                className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
              >
                <option value="">Select version…</option>
                {versions.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.name} ({v.status})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Starts On
              </label>
              <input
                type="date"
                value={form.starts_on}
                onChange={(e) => setForm((f) => ({ ...f, starts_on: e.target.value }))}
                className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Ends On
              </label>
              <input
                type="date"
                value={form.ends_on}
                onChange={(e) => setForm((f) => ({ ...f, ends_on: e.target.value }))}
                className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Type
              </label>
              <select
                value={form.calendar_type}
                onChange={(e) => setForm((f) => ({ ...f, calendar_type: e.target.value }))}
                className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
              >
                <option value="regular">Regular</option>
                <option value="weekend">Weekend</option>
                <option value="holiday">Holiday</option>
                <option value="special_event">Special Event</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Priority (higher wins)
              </label>
              <input
                type="number"
                value={form.priority}
                onChange={(e) => setForm((f) => ({ ...f, priority: e.target.value }))}
                className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
              />
            </div>
          </div>
          <div className="flex gap-2 mt-4">
            <button
              onClick={() => createEntry.mutate()}
              disabled={
                createEntry.isPending ||
                !form.menu_version_id ||
                !form.starts_on ||
                !form.ends_on
              }
              className="bg-primary-800 hover:bg-primary-900 text-white text-sm font-semibold px-4 py-2 rounded-lg disabled:opacity-50"
            >
              {createEntry.isPending ? "Saving…" : "Save"}
            </button>
            <button
              onClick={() => setShowForm(false)}
              className="text-sm text-slate-600 hover:text-slate-900 px-4 py-2"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {isLoading && <div className="text-slate-400 text-sm">Loading calendar…</div>}

      {!isLoading && entries.length === 0 && (
        <div className="card text-center py-10 text-slate-400 text-sm">
          No calendar entries yet. Add one to assign menus to date ranges.
        </div>
      )}

      <div className="space-y-2">
        {entries.map((entry) => (
          <div key={entry.id} className="card flex items-center justify-between gap-4">
            <div className="flex items-center gap-3 min-w-0">
              <span
                className={`text-xs font-semibold px-2 py-0.5 rounded-full whitespace-nowrap ${TYPE_COLORS[entry.calendar_type]}`}
              >
                {TYPE_LABELS[entry.calendar_type]}
              </span>
              <div className="min-w-0">
                <div className="text-sm font-semibold text-slate-800 truncate">
                  {entry.version_name}
                </div>
                <div className="text-xs text-slate-500">
                  {entry.starts_on} — {entry.ends_on} · Priority {entry.priority}
                </div>
              </div>
            </div>
            <button
              onClick={() => deleteEntry.mutate(entry.id)}
              disabled={deleteEntry.isPending}
              className="text-xs text-red-500 hover:text-red-700 shrink-0"
            >
              Remove
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
