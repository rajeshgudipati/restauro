import { useState } from "react";
import { useParams } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import AppLayout, { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";
import { cn } from "../../lib/utils";
import type { BomLine, BomResponse, BomRunStatus } from "../../types/api";

export default function BomReviewPage() {
  const { versionId } = useParams<{ versionId: string }>();
  const vid = Number(versionId);
  const qc = useQueryClient();

  const { data: bom, isLoading } = useQuery<BomResponse>({
    queryKey: ["bom", vid],
    queryFn: async () => (await api.get<BomResponse>(`/api/bom/${vid}`)).data,
    refetchInterval: (query) => {
      const status = query.state.data?.extraction_status;
      return status === "running" ? 2000 : false;
    },
  });

  const { data: runStatus } = useQuery<BomRunStatus>({
    queryKey: ["bom-run", vid],
    queryFn: async () =>
      (await api.get<BomRunStatus>(`/api/bom/${vid}/run-status`)).data,
  });

  const triggerExtract = useMutation({
    mutationFn: async () => {
      await api.post(`/api/bom/${vid}/extract`);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["bom", vid] });
      qc.invalidateQueries({ queryKey: ["bom-run", vid] });
    },
  });

  const confirmAll = useMutation({
    mutationFn: async () => {
      const resp = await api.post<{ confirmed_count: number }>(
        `/api/bom/${vid}/confirm-all-high-confidence`,
      );
      return resp.data;
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["bom", vid] }),
  });

  const lines = bom?.lines ?? [];
  const grouped = groupByItem(lines);
  const total = bom?.total_lines ?? 0;
  const confirmed = bom?.confirmed_lines ?? 0;
  const pct = total > 0 ? Math.round((confirmed / total) * 100) : 0;

  return (
    <AppLayout>
      <TopBar
        breadcrumb={
          <>
            Menu › <strong>Ingredient BOM Review</strong>
          </>
        }
        actions={
          <div className="flex gap-2">
            {bom?.high_confidence_pending != null &&
              bom.high_confidence_pending > 0 && (
                <button
                  onClick={() => confirmAll.mutate()}
                  disabled={confirmAll.isPending}
                  className="bg-ok text-white text-xs font-semibold px-3 py-1.5 rounded-lg disabled:opacity-50"
                >
                  ✓ Confirm All ≥85% ({bom.high_confidence_pending})
                </button>
              )}
            <button
              onClick={() => triggerExtract.mutate()}
              disabled={triggerExtract.isPending}
              className="bg-primary-800 hover:bg-primary-900 text-white text-xs font-semibold px-3 py-1.5 rounded-lg disabled:opacity-50"
            >
              {triggerExtract.isPending ? "Extracting…" : "Re-extract BOM"}
            </button>
          </div>
        }
      />

      <div className="flex-1 overflow-y-auto p-6">
        {/* Progress bar */}
        <div className="card mb-5">
          <div className="flex justify-between items-center mb-2">
            <div className="text-sm font-semibold text-slate-700">
              BOM Review Progress
            </div>
            <div className="text-sm font-bold text-slate-900">
              {confirmed}/{total} confirmed
            </div>
          </div>
          <div className="w-full bg-slate-100 rounded-full h-2">
            <div
              className="bg-ok h-2 rounded-full transition-all"
              style={{ width: `${pct}%` }}
            />
          </div>
          <div className="flex justify-between mt-2 text-xs text-slate-400">
            <span>{pct}% complete</span>
            {runStatus && (
              <span className="capitalize">
                Last run: {runStatus.status}
              </span>
            )}
          </div>
        </div>

        {isLoading && (
          <div className="text-slate-400 text-sm">Loading BOM…</div>
        )}

        {bom?.extraction_status === "failed" && lines.length === 0 && (
          <div className="card mb-4 border-danger/30 bg-danger-lt">
            <div className="font-semibold text-danger text-sm mb-1">
              Extraction failed
            </div>
            <div className="text-xs text-slate-600 mb-3">
              The AI extraction did not complete. Click Re-extract BOM to try again.
            </div>
            <button
              onClick={() => triggerExtract.mutate()}
              disabled={triggerExtract.isPending}
              className="bg-primary-800 hover:bg-primary-900 text-white text-xs font-semibold px-3 py-1.5 rounded-lg disabled:opacity-50"
            >
              Re-extract BOM
            </button>
          </div>
        )}

        {!isLoading && lines.length === 0 && bom?.extraction_status !== "failed" && (
          <EmptyState onExtract={() => triggerExtract.mutate()} />
        )}

        {bom?.extraction_status === "running" && (
          <div className="card mb-4 flex items-center gap-3">
            <span className="text-2xl animate-spin">⚙️</span>
            <div>
              <div className="font-semibold text-slate-700 text-sm">
                AI is extracting ingredients…
              </div>
              <div className="text-xs text-slate-400">
                This usually takes 10–30 seconds
              </div>
            </div>
          </div>
        )}

        {grouped.map(({ itemName, itemId, lines: itemLines }) => (
          <ItemGroup
            key={itemId}
            itemName={itemName}
            lines={itemLines}
            onLineChange={() => qc.invalidateQueries({ queryKey: ["bom", vid] })}
          />
        ))}
      </div>
    </AppLayout>
  );
}

function groupByItem(
  lines: BomLine[],
): { itemId: number; itemName: string; lines: BomLine[] }[] {
  const map = new Map<number, { itemName: string; lines: BomLine[] }>();
  for (const line of lines) {
    if (!map.has(line.menu_item_id)) {
      map.set(line.menu_item_id, { itemName: line.item_name, lines: [] });
    }
    map.get(line.menu_item_id)!.lines.push(line);
  }
  return [...map.entries()].map(([itemId, v]) => ({ itemId, ...v }));
}

function ItemGroup({
  itemName,
  lines,
  onLineChange,
}: {
  itemName: string;
  lines: BomLine[];
  onLineChange: () => void;
}) {
  const allConfirmed = lines.every((l) => l.chef_confirmed);

  return (
    <div className="card mb-3">
      <div className="flex items-center justify-between mb-3">
        <div className="font-bold text-slate-800">{itemName}</div>
        {allConfirmed && (
          <span className="badge-ok text-xs">✓ All confirmed</span>
        )}
      </div>
      <div className="space-y-2">
        {lines.map((line) => (
          <BomLineRow key={line.id} line={line} onSave={onLineChange} />
        ))}
      </div>
    </div>
  );
}

function BomLineRow({
  line,
  onSave,
}: {
  line: BomLine;
  onSave: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const [qty, setQty] = useState(String(line.quantity_per_portion));
  const [unit, setUnit] = useState(line.unit);
  const confirm = useMutation({
    mutationFn: async () => {
      await api.post(`/api/bom/lines/${line.id}/confirm`);
    },
    onSuccess: onSave,
  });

  const update = useMutation({
    mutationFn: async () => {
      await api.put(`/api/bom/lines/${line.id}`, {
        quantity_per_portion: parseFloat(qty),
        unit,
      });
    },
    onSuccess: () => {
      setEditing(false);
      onSave();
    },
  });

  const remove = useMutation({
    mutationFn: async () => {
      await api.delete(`/api/bom/lines/${line.id}`);
    },
    onSuccess: onSave,
  });

  const confidence = line.ai_confidence;
  const confColor =
    confidence >= 0.85
      ? "text-ok"
      : confidence >= 0.5
        ? "text-warn-DEFAULT"
        : "text-danger";
  const confLabel =
    confidence >= 0.85 ? "High" : confidence >= 0.5 ? "Medium" : "Low";

  return (
    <div
      className={cn(
        "flex items-center gap-3 px-3 py-2 rounded-lg border text-sm",
        line.chef_confirmed
          ? "bg-ok-lt border-ok/30"
          : "bg-white border-slate-200",
      )}
    >
      {/* Confidence badge */}
      <span className={`text-xs font-bold w-14 shrink-0 ${confColor}`}>
        {Math.round(confidence * 100)}%{" "}
        <span className="font-normal">{confLabel}</span>
      </span>

      {/* Ingredient name */}
      <span className="flex-1 font-medium text-slate-700 truncate">
        {line.ingredient_name}
      </span>

      {/* Qty + unit (editable) */}
      {editing ? (
        <div className="flex items-center gap-1">
          <input
            type="number"
            value={qty}
            onChange={(e) => setQty(e.target.value)}
            className="w-20 border border-slate-300 rounded px-2 py-1 text-xs"
          />
          <select
            value={unit}
            onChange={(e) => setUnit(e.target.value)}
            className="border border-slate-300 rounded px-1 py-1 text-xs"
          >
            {["g", "ml", "each", "portion"].map((u) => (
              <option key={u} value={u}>
                {u}
              </option>
            ))}
          </select>
          <button
            onClick={() => update.mutate()}
            className="text-ok text-xs font-bold px-2 py-1 rounded hover:bg-ok-lt"
          >
            Save
          </button>
          <button
            onClick={() => setEditing(false)}
            className="text-slate-400 text-xs px-1"
          >
            ✕
          </button>
        </div>
      ) : (
        <span className="text-slate-500 text-xs w-24 text-right shrink-0">
          {line.quantity_per_portion} {line.unit}
        </span>
      )}

      {/* Actions */}
      {!line.chef_confirmed && !editing && (
        <div className="flex gap-1 shrink-0">
          <button
            onClick={() => confirm.mutate()}
            disabled={confirm.isPending}
            className="text-ok text-xs border border-ok/40 rounded px-2 py-1 hover:bg-ok-lt disabled:opacity-50"
          >
            ✓
          </button>
          <button
            onClick={() => setEditing(true)}
            className="text-primary-700 text-xs border border-primary-200 rounded px-2 py-1 hover:bg-primary-lt"
          >
            Edit
          </button>
          <button
            onClick={() => remove.mutate()}
            disabled={remove.isPending}
            className="text-danger text-xs border border-danger/20 rounded px-2 py-1 hover:bg-danger-lt disabled:opacity-50"
          >
            ✕
          </button>
        </div>
      )}

      {line.chef_confirmed && (
        <span className="text-ok text-xs font-semibold shrink-0">✓</span>
      )}
    </div>
  );
}

function EmptyState({ onExtract }: { onExtract: () => void }) {
  return (
    <div className="card text-center py-16">
      <div className="text-4xl mb-3">🧪</div>
      <div className="font-bold text-slate-700 mb-2">
        No ingredients extracted yet
      </div>
      <div className="text-slate-500 text-sm mb-5">
        Run the AI to extract ingredients for all dishes in this menu.
      </div>
      <button
        onClick={onExtract}
        className="inline-block bg-primary-800 hover:bg-primary-900 text-white text-sm font-semibold px-5 py-2.5 rounded-lg"
      >
        Extract Ingredients with AI
      </button>
    </div>
  );
}
