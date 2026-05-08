import { useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "../../lib/api";
import { useRestaurantId } from "../../hooks/useRestaurantId";

interface ScanResult {
  id: number;
  matched: boolean;
  discrepancy_flag: boolean;
  expected_qty: number | null;
}

interface OcrExtraction {
  ingredient_name: string;
  quantity: number;
  unit: string;
}

interface ScanItem {
  ingredient_name: string;
  scanned_qty: string;
  unit: string;
  discrepancy: boolean;
}

export default function ReceivingPage() {
  const restaurantId = useRestaurantId();
  const fileRef = useRef<HTMLInputElement>(null);

  const [poId, setPoId] = useState("");
  const [sessionId, setSessionId] = useState<number | null>(null);
  const [scanForm, setScanForm] = useState({ ingredient_name: "", scanned_qty: "", unit: "kg" });
  const [scans, setScans] = useState<ScanItem[]>([]);
  const [ocrExtractions, setOcrExtractions] = useState<OcrExtraction[]>([]);
  const [completeResult, setCompleteResult] = useState<{
    scans: number;
    discrepancies: { ingredient_name: string }[];
    supplemental_po_id: number | null;
  } | null>(null);
  const [errorMsg, setErrorMsg] = useState("");

  const startSession = useMutation({
    mutationFn: () =>
      api.post<{ id: number; status: string }>("/api/receiving/start", {
        restaurant_id: restaurantId,
        po_id: poId ? parseInt(poId) : undefined,
        scan_method: "manual",
      }),
    onSuccess: (res) => setSessionId(res.data.id),
    onError: () => setErrorMsg("Failed to start session."),
  });

  const submitScan = useMutation({
    mutationFn: () =>
      api.post<ScanResult>(`/api/receiving/${sessionId}/scan`, {
        ingredient_name: scanForm.ingredient_name,
        scanned_qty: parseFloat(scanForm.scanned_qty),
        unit: scanForm.unit,
      }),
    onSuccess: (res) => {
      setScans((prev) => [
        ...prev,
        {
          ingredient_name: scanForm.ingredient_name,
          scanned_qty: scanForm.scanned_qty,
          unit: scanForm.unit,
          discrepancy: res.data.discrepancy_flag,
        },
      ]);
      setScanForm((f) => ({ ...f, ingredient_name: "", scanned_qty: "" }));
    },
  });

  const uploadPhoto = useMutation({
    mutationFn: async (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return api.post<{ extractions: OcrExtraction[] }>(
        `/api/receiving/${sessionId}/photo`,
        fd,
        { headers: { "Content-Type": "multipart/form-data" } }
      );
    },
    onSuccess: (res) => setOcrExtractions(res.data.extractions),
  });

  const completeSession = useMutation({
    mutationFn: () => api.post(`/api/receiving/${sessionId}/complete`),
    onSuccess: (res) => {
      setCompleteResult(res.data as typeof completeResult);
    },
  });

  if (completeResult) {
    return (
      <div className="p-6 max-w-lg">
        <div className="card text-center space-y-2 py-8">
          <div className="text-2xl">✓</div>
          <h2 className="font-bold text-slate-800">Session Complete</h2>
          <p className="text-sm text-slate-600">{completeResult.scans} items received.</p>
          {completeResult.discrepancies.length > 0 && (
            <p className="text-sm text-amber-600">
              {completeResult.discrepancies.length} discrepancies flagged.
              {completeResult.supplemental_po_id && (
                <span> Supplemental PO #{completeResult.supplemental_po_id} created.</span>
              )}
            </p>
          )}
          <button
            onClick={() => {
              setCompleteResult(null);
              setSessionId(null);
              setScans([]);
              setPoId("");
            }}
            className="mt-2 text-sm text-primary-800 underline"
          >
            Start another session
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 max-w-2xl space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Receiving</h1>
        <p className="text-sm text-slate-500 mt-0.5">
          Scan in deliveries. Discrepancies automatically generate supplemental POs.
        </p>
      </div>

      {!sessionId ? (
        <div className="card space-y-4">
          <h2 className="font-semibold text-slate-800">Start Receiving Session</h2>
          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">
              PO ID (optional)
            </label>
            <input
              type="number"
              value={poId}
              onChange={(e) => setPoId(e.target.value)}
              placeholder="Leave blank for ad-hoc delivery"
              className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
            />
          </div>
          {errorMsg && <p className="text-xs text-red-600">{errorMsg}</p>}
          <button
            onClick={() => startSession.mutate()}
            disabled={startSession.isPending}
            className="bg-primary-800 hover:bg-primary-900 text-white text-sm font-semibold px-4 py-2 rounded-lg disabled:opacity-50"
          >
            {startSession.isPending ? "Starting…" : "Start Session"}
          </button>
        </div>
      ) : (
        <>
          <div className="card space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold text-slate-800">Session #{sessionId}</h2>
              <span className="text-xs bg-green-100 text-green-700 font-semibold px-2 py-0.5 rounded-full">
                OPEN
              </span>
            </div>

            <div className="grid grid-cols-3 gap-2">
              <div className="col-span-1">
                <label className="block text-xs font-medium text-slate-600 mb-1">
                  Ingredient
                </label>
                <input
                  type="text"
                  value={scanForm.ingredient_name}
                  onChange={(e) =>
                    setScanForm((f) => ({ ...f, ingredient_name: e.target.value }))
                  }
                  className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Qty</label>
                <input
                  type="number"
                  step="0.1"
                  value={scanForm.scanned_qty}
                  onChange={(e) => setScanForm((f) => ({ ...f, scanned_qty: e.target.value }))}
                  className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600 mb-1">Unit</label>
                <input
                  type="text"
                  value={scanForm.unit}
                  onChange={(e) => setScanForm((f) => ({ ...f, unit: e.target.value }))}
                  className="w-full border border-slate-200 rounded-lg px-3 py-2 text-sm"
                />
              </div>
            </div>
            <button
              onClick={() => submitScan.mutate()}
              disabled={
                submitScan.isPending || !scanForm.ingredient_name || !scanForm.scanned_qty
              }
              className="bg-slate-700 hover:bg-slate-800 text-white text-xs font-semibold px-3 py-1.5 rounded-lg disabled:opacity-50"
            >
              {submitScan.isPending ? "Saving…" : "Add Item"}
            </button>

            {scans.length > 0 && (
              <div className="space-y-1 pt-2 border-t border-slate-100">
                {scans.map((s, i) => (
                  <div key={i} className="flex items-center justify-between text-sm">
                    <span className="text-slate-700">{s.ingredient_name}</span>
                    <div className="flex items-center gap-2">
                      <span className="text-slate-500">
                        {s.scanned_qty} {s.unit}
                      </span>
                      {s.discrepancy && (
                        <span className="text-xs bg-amber-100 text-amber-700 px-1.5 py-0.5 rounded">
                          DISCREPANCY
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card space-y-3">
            <h2 className="font-semibold text-slate-800 text-sm">Packing Slip OCR</h2>
            <input
              ref={fileRef}
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) uploadPhoto.mutate(f);
              }}
            />
            <button
              onClick={() => fileRef.current?.click()}
              disabled={uploadPhoto.isPending}
              className="border border-slate-200 text-slate-600 text-xs font-semibold px-3 py-1.5 rounded-lg hover:bg-slate-50 disabled:opacity-50"
            >
              {uploadPhoto.isPending ? "Extracting…" : "Upload Packing Slip Photo"}
            </button>
            {ocrExtractions.length > 0 && (
              <div className="space-y-1">
                <p className="text-xs font-medium text-slate-500">
                  Extracted {ocrExtractions.length} items — review and add above:
                </p>
                {ocrExtractions.map((e, i) => (
                  <div key={i} className="text-xs text-slate-600">
                    {e.ingredient_name} — {e.quantity} {e.unit}
                  </div>
                ))}
              </div>
            )}
          </div>

          <button
            onClick={() => completeSession.mutate()}
            disabled={completeSession.isPending || scans.length === 0}
            className="w-full bg-primary-800 hover:bg-primary-900 text-white text-sm font-semibold px-4 py-2 rounded-lg disabled:opacity-50"
          >
            {completeSession.isPending ? "Completing…" : "Complete Receiving Session"}
          </button>
        </>
      )}
    </div>
  );
}
