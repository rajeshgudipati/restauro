import { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { api } from "../../lib/api";
import type {
  IntakeStatusResponse,
  IntakeValidationResponse,
  ValidationFlag,
} from "../../types/api";

const STEPS = [
  "Menu Upload",
  "AI Validation",
  "Ingredient BOM",
  "Price Shopping",
  "First Order",
];

export default function MenuValidatePage() {
  const { intakeId } = useParams<{ intakeId: string }>();
  const navigate = useNavigate();
  const [status, setStatus] = useState<string>("pending");
  const [validation, setValidation] = useState<IntakeValidationResponse | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!intakeId) return;
    let stopped = false;

    async function poll() {
      while (!stopped) {
        try {
          const resp = await api.get<IntakeStatusResponse>(
            `/api/menu/intake/${intakeId}/status`,
          );
          setStatus(resp.data.status);

          if (resp.data.status === "validated") {
            const vResp = await api.get<IntakeValidationResponse>(
              `/api/menu/intake/${intakeId}/validation`,
            );
            setValidation(vResp.data);
            break;
          }

          if (resp.data.status === "failed") {
            setError(resp.data.failure_reason ?? "AI processing failed.");
            break;
          }
        } catch {
          setError("Failed to load validation status.");
          break;
        }
        await new Promise((r) => setTimeout(r, 2000));
      }
    }

    void poll();
    return () => {
      stopped = true;
    };
  }, [intakeId]);

  async function handleApprove() {
    if (!intakeId) return;
    try {
      await api.post(`/api/menu/intake/${intakeId}/approve`);
      navigate("/menu/versions");
    } catch {
      setError("Failed to approve menu. Please try again.");
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <div className="max-w-4xl mx-auto px-6 py-8">
        <div className="flex items-start justify-between mb-6">
          <div>
            <h1 className="text-2xl font-black text-slate-900">
              ✅ Claude reviewed your menu
            </h1>
            {validation && (
              <p className="text-slate-500 text-sm mt-1">
                Score {validation.score}/100 · {validation.flags.length} items
                to review
              </p>
            )}
          </div>
          {validation && (
            <div className="flex gap-2">
              <button
                onClick={() => navigate("/menu/intake")}
                className="bg-slate-700 hover:bg-slate-800 text-white text-xs font-semibold px-3 py-1.5 rounded-lg transition-colors"
              >
                Edit Menu
              </button>
              <button
                onClick={handleApprove}
                className="bg-primary-800 hover:bg-primary-900 text-white text-xs font-semibold px-3 py-1.5 rounded-lg transition-colors"
              >
                Looks Good → Continue
              </button>
            </div>
          )}
        </div>

        <StepBar current={1} done={[0]} />

        {error && (
          <div className="mt-4 bg-danger-lt text-danger text-sm rounded-lg px-4 py-3">
            {error}
          </div>
        )}

        {!validation && !error && (
          <PollingState status={status} />
        )}

        {validation && (
          <div className="grid grid-cols-[1fr_320px] gap-5 mt-6">
            <div>
              <div className="font-bold text-slate-700 text-sm mb-4">
                AI Findings
              </div>
              {validation.flags.map((flag, i) => (
                <FlagCard key={i} flag={flag} />
              ))}
              {validation.flags.length === 0 && (
                <div className="val-flag info">
                  <span className="text-xl">✨</span>
                  <div>
                    <h4 className="font-bold text-slate-800 text-sm mb-1">
                      All checks passed
                    </h4>
                    <p className="text-sm text-slate-600">
                      No issues found with your menu. You&apos;re good to go!
                    </p>
                  </div>
                </div>
              )}
            </div>

            <ScoreCard validation={validation} onApprove={handleApprove} />
          </div>
        )}
      </div>
    </div>
  );
}

function PollingState({ status }: { status: string }) {
  return (
    <div className="card mt-6 text-center py-12">
      <div className="text-3xl mb-3 animate-pulse">🤖</div>
      <div className="font-bold text-slate-700 mb-2">
        Claude is reviewing your menu…
      </div>
      <div className="text-slate-400 text-sm capitalize">
        Status: {status.replace("_", " ")}
      </div>
    </div>
  );
}

function FlagCard({ flag }: { flag: ValidationFlag }) {
  const level = flag.level;
  return (
    <div className={`val-flag ${level}`}>
      <div className="text-xl shrink-0">
        {level === "error" ? "🚨" : level === "warning" ? "⚠️" : "💡"}
      </div>
      <div>
        <h4 className="font-bold text-slate-800 text-sm mb-1">
          {flag.field}
        </h4>
        <p className="text-sm text-slate-600">{flag.message}</p>
      </div>
    </div>
  );
}

function ScoreCard({
  validation,
  onApprove,
}: {
  validation: IntakeValidationResponse;
  onApprove: () => void;
}) {
  const score = validation.score ?? 0;
  const color =
    score >= 80
      ? "text-ok"
      : score >= 60
        ? "text-warn-DEFAULT"
        : "text-danger";
  const errors = validation.flags.filter((f) => f.level === "error");
  const warnings = validation.flags.filter((f) => f.level === "warning");
  const infos = validation.flags.filter((f) => f.level === "info");

  return (
    <div>
      <div className="card text-center mb-4">
        <div className="text-xs text-slate-400 font-semibold tracking-wider mb-2">
          MENU HEALTH SCORE
        </div>
        <div className={`text-6xl font-black ${color}`}>{score}</div>
        <div className="text-xs text-slate-400">/100</div>

        <div className="mt-4 flex flex-col gap-2 text-left">
          {errors.length > 0 && (
            <ScoreRow
              label={`${errors.length} error${errors.length > 1 ? "s" : ""}`}
              value="–15 each"
              color="text-danger"
            />
          )}
          {warnings.length > 0 && (
            <ScoreRow
              label={`${warnings.length} warning${warnings.length > 1 ? "s" : ""}`}
              value="–5 each"
              color="text-warn-DEFAULT"
            />
          )}
          {infos.length > 0 && (
            <ScoreRow
              label={`${infos.length} info`}
              value="–2 each"
              color="text-blue-500"
            />
          )}
        </div>
      </div>

      {errors.length > 0 && (
        <div className="bg-danger-lt rounded-xl px-4 py-3 text-sm text-danger mb-3">
          <div className="font-bold mb-1">Fix before going live</div>
          {errors.map((e, i) => (
            <div key={i}>• {e.message}</div>
          ))}
        </div>
      )}

      <button
        onClick={onApprove}
        className="w-full bg-primary-800 hover:bg-primary-900 text-white font-semibold py-2.5 rounded-lg text-sm transition-colors"
      >
        Approve &amp; Create Draft →
      </button>
    </div>
  );
}

function ScoreRow({
  label,
  value,
  color,
}: {
  label: string;
  value: string;
  color: string;
}) {
  return (
    <div className="flex justify-between text-xs">
      <span className="text-slate-500">{label}</span>
      <span className={`font-semibold ${color}`}>{value}</span>
    </div>
  );
}

function StepBar({ current, done }: { current: number; done: number[] }) {
  return (
    <div className="flex items-center gap-1 bg-white border border-slate-200 rounded-xl px-5 py-3">
      {STEPS.map((step, i) => (
        <div key={step} className="flex items-center gap-1">
          {i > 0 && <div className="w-6 h-px bg-slate-200 mx-1" />}
          <div
            className={
              done.includes(i)
                ? "step-bar-step done"
                : i === current
                  ? "step-bar-step active"
                  : "step-bar-step"
            }
          >
            <span className="w-5 h-5 rounded-full border-2 flex items-center justify-center text-[10px] font-bold shrink-0 border-current">
              {done.includes(i) ? "✓" : i + 1}
            </span>
            <span className="text-xs whitespace-nowrap">{step}</span>
          </div>
        </div>
      ))}
    </div>
  );
}
