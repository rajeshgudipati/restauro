import { useEffect, useRef, useState } from "react";
import { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";
import { useRestaurantId } from "../../hooks/useRestaurantId";

interface TableDef {
  id?: number;
  label: string;
  seats: number;
  section: string;
  x: number;
  y: number;
  shape: "square" | "round" | "bar";
  status?: string;
}

const SHAPE_STYLE: Record<string, string> = {
  square: "rounded-lg",
  round: "rounded-full",
  bar: "rounded-sm",
};

const CANVAS_W = 800;
const CANVAS_H = 500;

export default function FloorPlanEditorPage() {
  const rid = useRestaurantId();
  const [tables, setTables] = useState<TableDef[]>([]);
  const [dragging, setDragging] = useState<{ idx: number; ox: number; oy: number } | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [newTable, setNewTable] = useState<Omit<TableDef, "x" | "y" | "id">>({
    label: "", seats: 4, section: "Main", shape: "square",
  });
  const canvasRef = useRef<HTMLDivElement>(null);

  async function load() {
    const res = await api.get<{ tables: TableDef[] }>(`/api/floor-plans/${rid}`);
    setTables(
      res.data.tables.map((t) => ({
        ...t,
        shape: (t.shape as TableDef["shape"]) ?? "square",
        x: t.x ?? 0,
        y: t.y ?? 0,
      }))
    );
  }

  useEffect(() => {
    if (rid) load();
  }, [rid]);

  function handleMouseDown(e: React.MouseEvent, idx: number) {
    e.preventDefault();
    const rect = (e.target as HTMLElement).getBoundingClientRect();
    setDragging({ idx, ox: e.clientX - rect.left, oy: e.clientY - rect.top });
    setSelected(idx);
  }

  function handleMouseMove(e: React.MouseEvent) {
    if (!dragging || !canvasRef.current) return;
    const canvas = canvasRef.current.getBoundingClientRect();
    const x = Math.max(0, Math.min(CANVAS_W - 72, e.clientX - canvas.left - dragging.ox));
    const y = Math.max(0, Math.min(CANVAS_H - 72, e.clientY - canvas.top - dragging.oy));
    setTables((prev) =>
      prev.map((t, i) => (i === dragging.idx ? { ...t, x, y } : t))
    );
  }

  function handleMouseUp() {
    setDragging(null);
  }

  async function addTable() {
    if (!newTable.label.trim()) return;
    setSaving(true);

    // Build the full table list with positions
    const all: TableDef[] = [
      ...tables,
      { ...newTable, x: 20 + tables.length * 90, y: 20 },
    ];

    // PUT creates/updates table definitions in DB (no x/y in this call)
    await api.put(`/api/floor-plans/${rid}`, {
      name: "Main Floor",
      tables: all.map((t) => ({
        label: t.label, seats: t.seats, section: t.section,
      })),
    });

    // Reload to get DB-assigned IDs, but preserve our local x/y/shape
    const res = await api.get<{ tables: TableDef[] }>(`/api/floor-plans/${rid}`);
    const posMap = new Map(
      all.map((t) => [t.label, { x: t.x, y: t.y, shape: t.shape }])
    );
    const merged = res.data.tables.map((t) => ({
      ...t,
      shape: ((posMap.get(t.label)?.shape ?? t.shape ?? "square") as TableDef["shape"]),
      x: posMap.get(t.label)?.x ?? t.x ?? 0,
      y: posMap.get(t.label)?.y ?? t.y ?? 0,
    }));
    setTables(merged);

    // Persist positions for all tables so they survive a page reload
    const withIds = merged.filter((t) => t.id);
    if (withIds.length > 0) {
      await api.post(`/api/floor-plans/${rid}/layout`, {
        positions: withIds.map((t) => ({
          table_id: t.id, x: t.x, y: t.y, shape: t.shape,
        })),
      });
    }

    setNewTable({ label: "", seats: 4, section: "Main", shape: "square" });
    setSaving(false);
  }

  async function saveLayout() {
    setSaving(true);
    const tablesWithId = tables.filter((t) => t.id);
    if (tablesWithId.length > 0) {
      await api.post(`/api/floor-plans/${rid}/layout`, {
        positions: tablesWithId.map((t) => ({
          table_id: t.id,
          x: t.x,
          y: t.y,
          shape: t.shape,
        })),
      });
    }
    setSaving(false);
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  }

  function updateSelected(field: keyof TableDef, value: string | number) {
    if (selected === null) return;
    setTables((prev) =>
      prev.map((t, i) => (i === selected ? { ...t, [field]: value } : t))
    );
  }

  const sel = selected !== null ? tables[selected] : null;

  return (
    <>
      <TopBar breadcrumb="POS / Floor Plan Editor" />
      <div className="flex-1 overflow-hidden flex bg-surf">
        {/* Left: canvas */}
        <div className="flex-1 flex flex-col p-3 overflow-hidden">
          <div className="flex items-center justify-between mb-2">
            <p className="text-xs text-slate-500">
              Drag tables to position them on the floor
            </p>
            <button
              onClick={saveLayout}
              disabled={saving}
              className="px-4 py-1.5 rounded-lg bg-primary-600 hover:bg-primary-700 text-white text-sm font-semibold disabled:opacity-50 transition-colors"
            >
              {saved ? "Saved!" : saving ? "Saving…" : "Save Layout"}
            </button>
          </div>

          <div
            ref={canvasRef}
            className="relative bg-slate-100 rounded-2xl border-2 border-dashed border-slate-300 overflow-hidden"
            style={{ width: CANVAS_W, height: CANVAS_H, maxWidth: "100%" }}
            onMouseMove={handleMouseMove}
            onMouseUp={handleMouseUp}
            onMouseLeave={handleMouseUp}
          >
            {tables.map((table, idx) => (
              <div
                key={table.id ?? idx}
                className={`absolute select-none cursor-grab active:cursor-grabbing
                  flex flex-col items-center justify-center
                  w-16 h-16 border-2 text-xs font-bold transition-shadow
                  ${SHAPE_STYLE[table.shape]}
                  ${selected === idx
                    ? "border-primary-500 bg-primary-100 shadow-lg"
                    : "border-slate-400 bg-white shadow-sm hover:shadow-md"
                  }`}
                style={{ left: table.x, top: table.y }}
                onMouseDown={(e) => handleMouseDown(e, idx)}
              >
                <span className="text-sm">{table.label}</span>
                <span className="text-[10px] text-slate-500">{table.seats}p</span>
              </div>
            ))}

            {tables.length === 0 && (
              <div className="absolute inset-0 flex items-center justify-center text-slate-400 text-sm">
                Add tables using the panel on the right
              </div>
            )}
          </div>
        </div>

        {/* Right: controls */}
        <div className="w-64 shrink-0 border-l border-slate-200 p-4 overflow-y-auto flex flex-col gap-4">
          {/* Add new table */}
          <div>
            <p className="text-xs font-bold uppercase tracking-widest text-slate-400 mb-2">
              Add Table
            </p>
            <div className="space-y-2">
              <input
                placeholder="Label (e.g. T1)"
                value={newTable.label}
                onChange={(e) => setNewTable((p) => ({ ...p, label: e.target.value }))}
                className="w-full border border-slate-300 rounded-lg px-3 py-1.5 text-sm"
              />
              <div className="flex gap-2">
                <input
                  type="number"
                  min={1}
                  placeholder="Seats"
                  value={newTable.seats}
                  onChange={(e) =>
                    setNewTable((p) => ({ ...p, seats: parseInt(e.target.value) || 4 }))
                  }
                  className="w-1/2 border border-slate-300 rounded-lg px-2 py-1.5 text-sm"
                />
                <input
                  placeholder="Section"
                  value={newTable.section}
                  onChange={(e) => setNewTable((p) => ({ ...p, section: e.target.value }))}
                  className="w-1/2 border border-slate-300 rounded-lg px-2 py-1.5 text-sm"
                />
              </div>
              <select
                value={newTable.shape}
                onChange={(e) =>
                  setNewTable((p) => ({
                    ...p, shape: e.target.value as TableDef["shape"],
                  }))
                }
                className="w-full border border-slate-300 rounded-lg px-2 py-1.5 text-sm"
              >
                <option value="square">Square</option>
                <option value="round">Round</option>
                <option value="bar">Bar</option>
              </select>
              <button
                onClick={addTable}
                disabled={saving || !newTable.label.trim()}
                className="w-full py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold disabled:opacity-50 transition-colors"
              >
                Add Table
              </button>
            </div>
          </div>

          {/* Edit selected */}
          {sel && (
            <div>
              <p className="text-xs font-bold uppercase tracking-widest text-slate-400 mb-2">
                Edit: {sel.label}
              </p>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between text-slate-600">
                  <span>Position</span>
                  <span>
                    ({Math.round(sel.x)}, {Math.round(sel.y)})
                  </span>
                </div>
                <select
                  value={sel.shape}
                  onChange={(e) =>
                    updateSelected("shape", e.target.value)
                  }
                  className="w-full border border-slate-300 rounded-lg px-2 py-1.5"
                >
                  <option value="square">Square</option>
                  <option value="round">Round</option>
                  <option value="bar">Bar</option>
                </select>
                <input
                  type="number"
                  min={1}
                  value={sel.seats}
                  onChange={(e) =>
                    updateSelected("seats", parseInt(e.target.value) || 1)
                  }
                  className="w-full border border-slate-300 rounded-lg px-2 py-1.5"
                  placeholder="Seats"
                />
              </div>
            </div>
          )}

          {/* Table list */}
          <div>
            <p className="text-xs font-bold uppercase tracking-widest text-slate-400 mb-2">
              Tables ({tables.length})
            </p>
            <ul className="space-y-1">
              {tables.map((t, idx) => (
                <li
                  key={t.id ?? idx}
                  onClick={() => setSelected(idx)}
                  className={`px-2 py-1.5 rounded-lg text-sm cursor-pointer flex justify-between ${
                    selected === idx
                      ? "bg-primary-100 text-primary-700"
                      : "hover:bg-slate-100"
                  }`}
                >
                  <span className="font-semibold">{t.label}</span>
                  <span className="text-slate-400">{t.section} · {t.seats}p</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </>
  );
}
