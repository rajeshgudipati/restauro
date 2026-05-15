import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";
import { cn } from "../../lib/utils";

interface NavItem {
  icon: string;
  label: string;
  to: string;
}

interface NavSection {
  title: string;
  items: NavItem[];
}

const OWNER_NAV: NavSection[] = [
  {
    title: "Overview",
    items: [
      { icon: "📊", label: "Dashboard", to: "/dashboard" },
    ],
  },
  {
    title: "Menu",
    items: [
      { icon: "🍽️", label: "Menu Versions", to: "/menu/versions" },
      { icon: "📥", label: "Menu Intake", to: "/menu/intake" },
    ],
  },
  {
    title: "Procurement",
    items: [
      { icon: "📅", label: "Menu Calendar", to: "/procurement/calendar" },
      { icon: "💰", label: "Price Comparison", to: "/procurement/prices" },
      { icon: "📦", label: "Purchase Orders", to: "/procurement/pos" },
    ],
  },
  {
    title: "Inventory",
    items: [
      { icon: "📊", label: "Stock Levels", to: "/inventory/live" },
      { icon: "📬", label: "Receiving", to: "/inventory/receiving" },
      { icon: "🗑️", label: "Waste Log", to: "/inventory/waste" },
    ],
  },
  {
    title: "POS",
    items: [
      { icon: "🪑", label: "Floor Plan", to: "/pos/floor-plan" },
      { icon: "✏️", label: "Edit Floor Plan", to: "/pos/floor-plan/editor" },
      { icon: "🍳", label: "Kitchen Display", to: "/pos/kitchen" },
      { icon: "💵", label: "Shift", to: "/pos/shift" },
    ],
  },
  {
    title: "Finance",
    items: [
      { icon: "📈", label: "Today", to: "/finance/dashboard" },
      { icon: "📊", label: "P&L", to: "/finance/pnl" },
      { icon: "💧", label: "Cash Flow", to: "/finance/cash-flow" },
      { icon: "🔍", label: "COGS Variance", to: "/finance/cogs-variance" },
    ],
  },
  {
    title: "Staff",
    items: [
      { icon: "🕐", label: "Timesheets", to: "/staff/timesheets" },
    ],
  },
  {
    title: "Invoices",
    items: [
      { icon: "📬", label: "Invoice Inbox", to: "/invoices" },
    ],
  },
  {
    title: "Payroll",
    items: [
      { icon: "💸", label: "Run Payroll", to: "/payroll" },
    ],
  },
  {
    title: "Payments",
    items: [
      { icon: "🏦", label: "Vendor Payments", to: "/payments/vendor" },
    ],
  },
  {
    title: "Tax",
    items: [
      { icon: "📅", label: "Tax Calendar", to: "/tax/calendar" },
      { icon: "📋", label: "Remittance", to: "/tax/remittance" },
    ],
  },
];

const CHEF_NAV: NavSection[] = [
  {
    title: "Menu",
    items: [
      { icon: "🍽️", label: "Menu Versions", to: "/menu/versions" },
      { icon: "📥", label: "Menu Intake", to: "/menu/intake" },
    ],
  },
  {
    title: "Inventory",
    items: [
      { icon: "📊", label: "Stock Levels", to: "/inventory/live" },
      { icon: "📬", label: "Receiving", to: "/inventory/receiving" },
      { icon: "🗑️", label: "Waste Log", to: "/inventory/waste" },
    ],
  },
  {
    title: "POS",
    items: [
      { icon: "🍳", label: "Kitchen Display", to: "/pos/kitchen" },
    ],
  },
];

function navForRole(role: string): NavSection[] {
  if (role === "chef") return CHEF_NAV;
  return OWNER_NAV;
}

export default function Sidebar() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const sections = navForRole(user?.role ?? "owner");
  const initials = (user?.name ?? "??")
    .split(" ")
    .map((w) => w[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
  const restaurantName = localStorage.getItem("restauro_restaurant_name");

  function handleLogout() {
    logout();
    navigate("/login");
  }

  return (
    <nav className="w-[220px] shrink-0 bg-sb flex flex-col overflow-y-auto">
      <NavLink
        to="/"
        className="flex items-center gap-1 px-4 pt-3 pb-1 text-xs text-slate-500 hover:text-slate-300 transition-colors"
      >
        ← All Locations
      </NavLink>

      <NavLink to="/dashboard" className="flex items-center gap-2 px-4 pt-2 pb-1 hover:opacity-80 transition-opacity">
        <span className="text-xl">🍽️</span>
        <span className="text-white font-black text-lg tracking-tight">
          Restauro
        </span>
      </NavLink>

      <div className="px-4 pb-4 text-xs text-slate-400">
        {restaurantName && (
          <div className="text-slate-200 font-semibold truncate mb-0.5">{restaurantName}</div>
        )}
        <div className="truncate">{user?.name}</div>
        <div className="capitalize">{user?.role}</div>
      </div>

      <div className="flex-1 px-2 pb-4">
        {sections.map((section) => (
          <div key={section.title} className="mb-2">
            <div className="px-3 pt-3 pb-1 text-[10px] font-bold uppercase tracking-widest text-slate-500">
              {section.title}
            </div>
            <ul className="space-y-0.5">
              {section.items.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    className={({ isActive }) =>
                      cn("sidebar-link", isActive && "active")
                    }
                  >
                    <span>{item.icon}</span>
                    <span>{item.label}</span>
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      <div className="px-3 pb-5 border-t border-white/10 pt-4">
        <button
          onClick={handleLogout}
          className="flex items-center gap-3 w-full px-2 py-2 rounded-lg hover:bg-white/10 transition-colors"
        >
          <div className="w-7 h-7 rounded-full bg-primary-800 flex items-center justify-center text-white text-xs font-bold">
            {initials}
          </div>
          <div className="text-left min-w-0">
            <div className="text-slate-200 text-xs font-semibold truncate">
              {user?.name}
            </div>
            <div className="text-slate-500 text-[10px]">Sign out</div>
          </div>
        </button>
      </div>
    </nav>
  );
}
