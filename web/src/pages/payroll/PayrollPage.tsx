import { useEffect, useState } from "react";
import { TopBar } from "../../components/layout/AppLayout";
import { api } from "../../lib/api";
import { useRestaurantId } from "../../hooks/useRestaurantId";

interface EmployeePreview {
  staff_id: number;
  name: string;
  hourly_rate: number;
  total_hours: number;
  regular_hours: number;
  overtime_hours: number;
  regular_pay: number;
  overtime_pay: number;
  tips: number;
  gross_pay: number;
}

interface PreviewData {
  period_start: string;
  period_end: string;
  employee_count: number;
  total_gross: number;
  total_tips: number;
  employees: EmployeePreview[];
}

interface PayrollRun {
  id: number;
  period_start: string;
  period_end: string;
  gusto_run_id: string;
  status: string;
  total_gross: number;
  total_tips: number;
  submitted_at: string | null;
}

function fmt(n: number) {
  return n.toLocaleString("en-US", { style: "currency", currency: "USD" });
}

function mondayOfWeek(d: Date): string {
  const day = d.getDay();
  const diff = (day === 0 ? -6 : 1 - day);
  const mon = new Date(d);
  mon.setDate(d.getDate() + diff);
  return mon.toISOString().slice(0, 10);
}

function sundayOfWeek(monStr: string): string {
  const d = new Date(monStr + "T00:00:00");
  d.setDate(d.getDate() + 6);
  return d.toISOString().slice(0, 10);
}

export default function PayrollPage() {
  const rid = useRestaurantId();

  const defaultMon = mondayOfWeek(new Date());
  const [periodStart, setPeriodStart] = useState(defaultMon);
  const [periodEnd, setPeriodEnd] = useState(sundayOfWeek(defaultMon));
  const [preview, setPreview] = useState<PreviewData | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [runs, setRuns] = useState<PayrollRun[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [runError, setRunError] = useState("");

  function loadPreview() {
    setLoadingPreview(true);
    api
      .get<PreviewData>(
        `/api/payroll/preview?restaurant_id=${rid}&period_start=${periodStart}&period_end=${periodEnd}`
      )
      .then((r) => setPreview(r.data))
      .catch(console.error)
      .finally(() => setLoadingPreview(false));
  }

  function loadRuns() {
    api
      .get<{ runs: PayrollRun[] }>(`/api/payroll/runs?restaurant_id=${rid}`)
      .then((r) => setRuns(r.data.runs))
      .catch(console.error);
  }

  useEffect(() => {
    if (rid) {
      loadPreview();
      loadRuns();
    }
  }, [rid]);

  // Sync end date when start changes
  useEffect(() => {
    setPeriodEnd(sundayOfWeek(periodStart));
  }, [periodStart]);

  async function runPayroll() {
    if (!preview || preview.employee_count === 0) return;
    if (
      !window.confirm(
        `Submit payroll for ${preview.employee_count} employee(s)? Total gross: ${fmt(preview.total_gross)}`
      )
    )
      return;
    setSubmitting(true);
    setRunError("");
    try {
      await api.post("/api/payroll/run", {
        restaurant_id: rid,
        period_start: periodStart,
        period_end: periodEnd,
      });
      loadRuns();
    } catch (e: unknown) {
      setRunError(
        (e as { response?: { data?: { detail?: string } } })?.response?.data
          ?.detail ?? "Payroll run failed"
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex-1 flex flex-col overflow-hidden">
      <TopBar breadcrumb="Payroll" />
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {/* Period selector */}
        <div className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5">
          <h3 className="font-semibold text-slate-700 mb-4">Pay Period</h3>
          <div className="flex flex-wrap items-end gap-4">
            <div>
              <label className="text-xs font-semibold text-slate-400 uppercase tracking-wider block mb-1">
                Start
              </label>
              <input
                type="date"
                value={periodStart}
                onChange={(e) => setPeriodStart(e.target.value)}
                className="border border-slate-200 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
              />
            </div>
            <div>
              <label className="text-xs font-semibold text-slate-400 uppercase tracking-wider block mb-1">
                End
              </label>
              <input
                type="date"
                value={periodEnd}
                onChange={(e) => setPeriodEnd(e.target.value)}
                className="border border-slate-200 rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary-500"
              />
            </div>
            <button
              onClick={loadPreview}
              disabled={loadingPreview}
              className="bg-slate-100 text-slate-700 font-semibold text-sm px-4 py-1.5 rounded-lg hover:bg-slate-200 disabled:opacity-50"
            >
              {loadingPreview ? "Loading…" : "Preview"}
            </button>
          </div>
        </div>

        {/* Preview table */}
        {preview && (
          <div className="bg-white rounded-2xl border border-slate-100 shadow-sm overflow-hidden">
            <div className="flex items-center justify-between px-5 py-3 border-b border-slate-100 bg-slate-50">
              <div>
                <span className="font-semibold text-slate-700">
                  Payroll Preview
                </span>
                <span className="text-slate-400 text-xs ml-3">
                  {preview.period_start} → {preview.period_end}
                </span>
              </div>
              <div className="flex items-center gap-4">
                <div className="text-right">
                  <p className="text-xs text-slate-400">Total Gross</p>
                  <p className="font-black text-slate-900">
                    {fmt(preview.total_gross)}
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-xs text-slate-400">Total Tips</p>
                  <p className="font-semibold text-slate-700">
                    {fmt(preview.total_tips)}
                  </p>
                </div>
                <button
                  disabled={
                    submitting ||
                    preview.employee_count === 0
                  }
                  onClick={runPayroll}
                  className="bg-primary-600 text-white font-semibold text-sm px-5 py-2 rounded-lg hover:bg-primary-700 disabled:opacity-50"
                >
                  {submitting
                    ? "Submitting…"
                    : `Run Payroll (${preview.employee_count})`}
                </button>
              </div>
            </div>

            {runError && (
              <div className="px-5 py-2 bg-red-50 text-red-600 text-sm border-b border-red-100">
                {runError}
              </div>
            )}

            {preview.employee_count === 0 ? (
              <div className="p-8 text-center text-slate-400 text-sm">
                No approved timesheets in this period
              </div>
            ) : (
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-xs text-slate-400 uppercase tracking-wider border-b border-slate-100">
                    <th className="px-5 py-2.5 text-left">Employee</th>
                    <th className="px-5 py-2.5 text-right">Rate</th>
                    <th className="px-5 py-2.5 text-right">Reg hrs</th>
                    <th className="px-5 py-2.5 text-right">OT hrs</th>
                    <th className="px-5 py-2.5 text-right">Reg Pay</th>
                    <th className="px-5 py-2.5 text-right">OT Pay</th>
                    <th className="px-5 py-2.5 text-right">Tips</th>
                    <th className="px-5 py-2.5 text-right">Gross</th>
                  </tr>
                </thead>
                <tbody>
                  {preview.employees.map((emp) => (
                    <tr
                      key={emp.staff_id}
                      className="border-b border-slate-50 last:border-0 hover:bg-slate-50/50"
                    >
                      <td className="px-5 py-3 font-medium text-slate-800">
                        {emp.name}
                      </td>
                      <td className="px-5 py-3 text-right text-slate-500">
                        {fmt(emp.hourly_rate)}/h
                      </td>
                      <td className="px-5 py-3 text-right text-slate-600">
                        {emp.regular_hours.toFixed(2)}
                      </td>
                      <td className="px-5 py-3 text-right">
                        {emp.overtime_hours > 0 ? (
                          <span className="text-amber-600 font-semibold">
                            {emp.overtime_hours.toFixed(2)}
                          </span>
                        ) : (
                          <span className="text-slate-300">—</span>
                        )}
                      </td>
                      <td className="px-5 py-3 text-right text-slate-600">
                        {fmt(emp.regular_pay)}
                      </td>
                      <td className="px-5 py-3 text-right">
                        {emp.overtime_pay > 0 ? (
                          <span className="text-amber-600 font-semibold">
                            {fmt(emp.overtime_pay)}
                          </span>
                        ) : (
                          <span className="text-slate-300">—</span>
                        )}
                      </td>
                      <td className="px-5 py-3 text-right text-emerald-600 font-medium">
                        {emp.tips > 0 ? fmt(emp.tips) : "—"}
                      </td>
                      <td className="px-5 py-3 text-right font-black text-slate-900">
                        {fmt(emp.gross_pay)}
                      </td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  <tr className="bg-slate-50 border-t border-slate-200">
                    <td
                      colSpan={6}
                      className="px-5 py-2.5 text-right text-xs font-bold text-slate-500 uppercase tracking-wider"
                    >
                      Total
                    </td>
                    <td className="px-5 py-2.5 text-right font-semibold text-emerald-600">
                      {fmt(preview.total_tips)}
                    </td>
                    <td className="px-5 py-2.5 text-right font-black text-slate-900">
                      {fmt(preview.total_gross)}
                    </td>
                  </tr>
                </tfoot>
              </table>
            )}
          </div>
        )}

        {/* Run history */}
        {runs.length > 0 && (
          <div className="bg-white rounded-2xl border border-slate-100 shadow-sm overflow-hidden">
            <div className="px-5 py-3 border-b border-slate-100 bg-slate-50">
              <h3 className="font-semibold text-slate-700 text-sm">
                Payroll History
              </h3>
            </div>
            <table className="w-full text-sm">
              <thead>
                <tr className="text-xs text-slate-400 uppercase tracking-wider border-b border-slate-100">
                  <th className="px-5 py-2.5 text-left">Period</th>
                  <th className="px-5 py-2.5 text-right">Total Gross</th>
                  <th className="px-5 py-2.5 text-right">Tips</th>
                  <th className="px-5 py-2.5 text-center">Status</th>
                  <th className="px-5 py-2.5 text-left">Run ID</th>
                  <th className="px-5 py-2.5 text-left">Submitted</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((run) => (
                  <tr
                    key={run.id}
                    className="border-b border-slate-50 last:border-0 hover:bg-slate-50/50"
                  >
                    <td className="px-5 py-3 text-slate-700">
                      {run.period_start} → {run.period_end}
                    </td>
                    <td className="px-5 py-3 text-right font-semibold text-slate-800">
                      {fmt(run.total_gross)}
                    </td>
                    <td className="px-5 py-3 text-right text-emerald-600">
                      {fmt(run.total_tips)}
                    </td>
                    <td className="px-5 py-3 text-center">
                      <span
                        className={`text-xs font-semibold px-2 py-0.5 rounded-full ${
                          run.status === "submitted"
                            ? "bg-emerald-100 text-emerald-700"
                            : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {run.status}
                      </span>
                    </td>
                    <td className="px-5 py-3 text-slate-500 font-mono text-xs">
                      {run.gusto_run_id}
                    </td>
                    <td className="px-5 py-3 text-slate-500 text-xs">
                      {run.submitted_at
                        ? new Date(run.submitted_at).toLocaleString()
                        : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
