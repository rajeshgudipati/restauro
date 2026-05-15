import { useState } from "react";
import { api } from "../../lib/api";

type State = "idle" | "loading" | "error";

export default function OdooErpPage() {
  const [state, setState] = useState<State>("idle");
  const [errorMsg, setErrorMsg] = useState("");

  async function openErp() {
    setState("loading");
    setErrorMsg("");
    try {
      const resp = await api.get<{
        odoo_url: string;
        db: string;
        chain_id: number | null;
      }>("/api/me/odoo-session");
      const { odoo_url, db, chain_id } = resp.data;
      // Opens Odoo login page with DB pre-selected. Owner logs in with their
      // Restauro signup email and password.
      const next = chain_id
        ? `/web#action=restauro_core.action_restauro_chain&id=${chain_id}&view_type=form`
        : `/web#action=restauro_core.action_restauro_chain&view_type=list`;
      window.open(
        `${odoo_url}/web/login?db=${encodeURIComponent(db)}&redirect=${encodeURIComponent(next)}`,
        "_blank",
        "noopener,noreferrer"
      );
      setState("idle");
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
        "Could not connect to ERP";
      setErrorMsg(msg);
      setState("error");
    }
  }

  return (
    <div className="flex-1 flex items-center justify-center p-8">
      <div className="max-w-sm text-center space-y-5">
        <div className="text-5xl">⚙️</div>
        <h2 className="text-lg font-semibold text-slate-200">Odoo ERP</h2>
        <p className="text-slate-400 text-sm leading-relaxed">
          Opens your dedicated ERP instance in a new browser tab. Log in with
          the same email and password you used to sign up.
        </p>

        {state === "error" && (
          <p className="text-red-400 text-sm bg-red-400/10 border border-red-400/20 rounded-lg px-4 py-3">
            {errorMsg}
          </p>
        )}

        <button
          onClick={openErp}
          disabled={state === "loading"}
          className="w-full px-5 py-3 bg-primary-700 hover:bg-primary-600 disabled:opacity-50 text-white text-sm font-semibold rounded-xl transition-colors"
        >
          {state === "loading" ? "Connecting…" : "Open ERP in New Tab"}
        </button>

        <p className="text-slate-600 text-xs">
          You can also access the ERP from the chain dashboard header.
        </p>
      </div>
    </div>
  );
}
