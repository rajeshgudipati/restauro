import AppLayout, { TopBar } from "../components/layout/AppLayout";
import { useAuth } from "../hooks/useAuth";

export default function DashboardPage() {
  const { user } = useAuth();

  const greeting = () => {
    const h = new Date().getHours();
    if (h < 12) return "Good morning";
    if (h < 17) return "Good afternoon";
    return "Good evening";
  };

  return (
    <AppLayout>
      <TopBar
        breadcrumb={
          <>
            {greeting()}, {user?.name} 👋
          </>
        }
      />
      <div className="flex-1 overflow-y-auto p-6">
        <div className="grid grid-cols-3 gap-5 mb-6">
          <KpiCard icon="🍽️" label="Menu Versions" value="—" />
          <KpiCard icon="📥" label="Pending Intakes" value="—" />
          <KpiCard icon="✅" label="Active Menu" value="—" />
        </div>

        <div className="card">
          <h3 className="font-bold text-slate-700 mb-3">Quick Actions</h3>
          <div className="flex flex-col gap-2">
            <ActionLink href="/menu/intake" icon="📥">
              Upload a new menu
            </ActionLink>
            <ActionLink href="/menu/versions" icon="🍽️">
              Manage menu versions
            </ActionLink>
          </div>
        </div>
      </div>
    </AppLayout>
  );
}

function KpiCard({
  icon,
  label,
  value,
}: {
  icon: string;
  label: string;
  value: string;
}) {
  return (
    <div className="card flex items-center gap-4">
      <div className="text-2xl">{icon}</div>
      <div>
        <div className="text-xs text-slate-500 font-medium">{label}</div>
        <div className="text-xl font-black text-slate-900">{value}</div>
      </div>
    </div>
  );
}

function ActionLink({
  href,
  icon,
  children,
}: {
  href: string;
  icon: string;
  children: React.ReactNode;
}) {
  return (
    <a
      href={href}
      className="flex items-center gap-3 px-4 py-2.5 rounded-lg border border-slate-200 hover:border-primary-500 hover:bg-primary-lt text-sm font-medium text-slate-700 transition-colors"
    >
      <span>{icon}</span>
      {children}
    </a>
  );
}
