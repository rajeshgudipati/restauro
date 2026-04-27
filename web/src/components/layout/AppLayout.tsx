import type { ReactNode } from "react";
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

export default function AppLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex h-screen overflow-hidden">
      <Sidebar />
      <main className="flex-1 flex flex-col overflow-hidden bg-surf">
        {children}
      </main>
    </div>
  );
}
