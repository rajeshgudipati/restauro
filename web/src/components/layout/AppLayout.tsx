import type { ReactNode } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { OshButton, OshPanel } from "@restauro/osh";
import Sidebar from "./Sidebar";

interface TopBarProps {
  breadcrumb: ReactNode;
  actions?: ReactNode;
}

export function TopBar({ breadcrumb, actions }: TopBarProps) {
  return (
    <div className="flex items-center justify-between px-6 py-3 border-b border-slate-200 bg-white">
      <div className="text-sm text-slate-500">{breadcrumb}</div>
      {actions && <div className="flex items-center gap-3">{actions}</div>}
    </div>
  );
}

function NavStrip() {
  const navigate = useNavigate();
  return (
    <div className="flex items-center gap-3 px-4 py-1.5 bg-white border-b border-slate-100 shrink-0">
      <button
        onClick={() => navigate(-1)}
        className="flex items-center gap-1 text-xs text-slate-400 hover:text-slate-700 transition-colors"
      >
        ← Back
      </button>
      <div className="w-px h-3 bg-slate-200" />
      <NavLink
        to="/dashboard"
        className="flex items-center gap-1 text-xs text-slate-400 hover:text-slate-700 transition-colors"
      >
        ⌂ Home
      </NavLink>
    </div>
  );
}

export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar />
      <div className="flex-1 flex flex-col overflow-hidden">
        <NavStrip />
        <main className="flex-1 flex flex-col overflow-y-auto bg-surf">
          {children}
        </main>
      </div>

      {/* On Screen Help — floating button + slide-over panel */}
      <OshButton />
      <OshPanel />
    </div>
  );
}
