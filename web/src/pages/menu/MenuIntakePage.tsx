import { useState, type ChangeEvent } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../../lib/api";
import type { IntakeSubmitResponse } from "../../types/api";

type UploadMethod = "text" | "pdf";

const STEPS = [
  "Menu Upload",
  "AI Validation",
  "Ingredient BOM",
  "Price Shopping",
  "First Order",
];

export default function MenuIntakePage() {
  const navigate = useNavigate();
  const [method, setMethod] = useState<UploadMethod>("text");
  const [text, setText] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // Static restaurant_id — will be resolved from JWT tenant context in Build 3.
  const restaurantId = 1;

  async function handleSubmit() {
    setError("");
    if (method === "text" && text.trim().length === 0) {
      setError("Please paste your menu text before continuing.");
      return;
    }
    if (method === "pdf" && !file) {
      setError("Please select a PDF file before continuing.");
      return;
    }

    setLoading(true);
    try {
      const form = new FormData();
      form.append("restaurant_id", String(restaurantId));
      form.append("input_type", method);
      if (method === "text") {
        form.append("raw_content", text);
      } else if (file) {
        form.append("file", file);
      }

      const resp = await api.post<IntakeSubmitResponse>(
        "/api/menu/intake",
        form,
      );
      navigate(`/menu/intake/${resp.data.intake_id}/validate`);
    } catch (err: unknown) {
      const msg =
        err instanceof Error ? err.message : "Failed to submit menu. Please try again.";
      setError(msg);
    } finally {
      setLoading(false);
    }
  }

  const lineCount = text.trim().split("\n").filter(Boolean).length;

  return (
    <div className="min-h-screen bg-slate-50">
      <div className="max-w-4xl mx-auto px-6 py-8">
        <div className="flex items-start justify-between mb-6">
          <div>
            <h1 className="text-2xl font-black text-slate-900">
              🍽️ Tell us your menu
            </h1>
            <p className="text-slate-500 text-sm mt-1">
              Our AI handles ingredients, ordering, receiving, and restocking
              from here.
            </p>
          </div>
          <span className="badge-warn">Step 1 of 5</span>
        </div>

        <StepBar current={0} />

        <div className="grid grid-cols-2 gap-5 mt-6">
          <div>
            <div className="font-semibold text-slate-700 text-sm mb-3">
              How would you like to share your menu?
            </div>
            <div className="flex flex-col gap-2">
              <MethodCard
                icon="📋"
                title="Paste menu text"
                description="Copy from your website, Google Doc, or Word"
                active={method === "text"}
                onClick={() => setMethod("text")}
              />
              <MethodCard
                icon="📄"
                title="Upload PDF"
                description="We'll extract the menu automatically"
                active={method === "pdf"}
                onClick={() => setMethod("pdf")}
              />
              <MethodCard
                icon="📸"
                title="Take a photo"
                description="Photo of your printed menu — AI reads it"
                active={false}
                disabled
                onClick={() => {}}
              />
              <MethodCard
                icon="🌐"
                title="Paste your website URL"
                description="We'll scrape and parse the menu page"
                active={false}
                disabled
                onClick={() => {}}
              />
            </div>
          </div>

          <div>
            {method === "text" ? (
              <TextInput value={text} onChange={setText} lineCount={lineCount} />
            ) : (
              <PdfInput file={file} onChange={setFile} />
            )}
          </div>
        </div>

        {error && (
          <div className="mt-4 bg-danger-lt text-danger text-sm rounded-lg px-4 py-3">
            {error}
          </div>
        )}

        <div className="mt-5 bg-primary-lt rounded-xl px-5 py-4 flex gap-3 items-start">
          <span className="text-xl">✨</span>
          <div className="text-sm text-primary-700">
            <strong>What happens next:</strong> Our AI reads your menu, validates
            it for completeness and pricing, then automatically generates every
            ingredient you need — down to the gram. You just confirm. We take it
            from there.
          </div>
        </div>

        <div className="flex justify-end mt-6">
          <button
            onClick={handleSubmit}
            disabled={loading}
            className="bg-primary-800 hover:bg-primary-900 disabled:opacity-60 text-white font-semibold px-6 py-2.5 rounded-lg text-sm transition-colors"
          >
            {loading ? "Analyzing…" : "Analyze Menu with AI →"}
          </button>
        </div>
      </div>
    </div>
  );
}

function StepBar({ current }: { current: number }) {
  return (
    <div className="flex items-center gap-1 bg-white border border-slate-200 rounded-xl px-5 py-3">
      {STEPS.map((step, i) => (
        <div key={step} className="flex items-center gap-1">
          {i > 0 && <div className="w-6 h-px bg-slate-200 mx-1" />}
          <div
            className={
              i < current
                ? "step-bar-step done"
                : i === current
                  ? "step-bar-step active"
                  : "step-bar-step"
            }
          >
            <span className="w-5 h-5 rounded-full border-2 flex items-center justify-center text-[10px] font-bold shrink-0 border-current">
              {i < current ? "✓" : i + 1}
            </span>
            <span className="text-xs whitespace-nowrap">{step}</span>
          </div>
        </div>
      ))}
    </div>
  );
}

function MethodCard({
  icon,
  title,
  description,
  active,
  disabled,
  onClick,
}: {
  icon: string;
  title: string;
  description: string;
  active: boolean;
  disabled?: boolean;
  onClick: () => void;
}) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      className={`flex items-center gap-3 w-full text-left px-4 py-3 rounded-xl border-2 transition-colors ${
        active
          ? "border-primary-500 bg-primary-lt"
          : disabled
            ? "border-slate-200 bg-slate-50 opacity-50 cursor-not-allowed"
            : "border-slate-200 bg-white hover:border-primary-300"
      }`}
    >
      <span className="text-2xl shrink-0">{icon}</span>
      <div>
        <div
          className={`font-semibold text-sm ${active ? "text-primary-700" : "text-slate-700"}`}
        >
          {title}
        </div>
        <div className="text-xs text-slate-400">{description}</div>
      </div>
    </button>
  );
}

function TextInput({
  value,
  onChange,
  lineCount,
}: {
  value: string;
  onChange: (v: string) => void;
  lineCount: number;
}) {
  return (
    <div>
      <div className="font-semibold text-slate-700 text-sm mb-2">
        Paste your menu below
      </div>
      <textarea
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={"STARTERS\nCaesar Salad — $14\nSoup of the Day — $8\n\nMAINS\nGrilled Salmon — $32\n..."}
        className="w-full h-72 border border-slate-300 rounded-xl px-3 py-2.5 text-xs font-mono leading-relaxed resize-none focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent"
      />
      <div className="flex justify-between items-center mt-2 text-xs text-slate-400">
        <span>
          {lineCount > 0 ? `${lineCount} lines detected` : "Paste your menu above"}
        </span>
      </div>
    </div>
  );
}

function PdfInput({
  file,
  onChange,
}: {
  file: File | null;
  onChange: (f: File | null) => void;
}) {
  function handleChange(e: ChangeEvent<HTMLInputElement>) {
    onChange(e.target.files?.[0] ?? null);
  }

  return (
    <div>
      <div className="font-semibold text-slate-700 text-sm mb-2">
        Upload PDF menu
      </div>
      <label className="flex flex-col items-center justify-center h-72 border-2 border-dashed border-slate-300 rounded-xl cursor-pointer hover:border-primary-400 hover:bg-primary-lt transition-colors">
        <span className="text-4xl mb-3">📄</span>
        {file ? (
          <span className="text-sm font-medium text-slate-700">{file.name}</span>
        ) : (
          <>
            <span className="text-sm font-medium text-slate-600">
              Drag &amp; drop PDF, or click to browse
            </span>
            <span className="text-xs text-slate-400 mt-1">Max 20 MB</span>
          </>
        )}
        <input
          type="file"
          accept=".pdf"
          className="hidden"
          onChange={handleChange}
        />
      </label>
    </div>
  );
}
