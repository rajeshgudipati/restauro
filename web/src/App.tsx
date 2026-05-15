import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { OshProvider } from "@restauro/osh";
import restauroHelp from "./help/restauro-help";
import { AuthProvider } from "./hooks/useAuth";
import ProtectedRoute from "./components/ProtectedRoute";
import AuthRoute from "./components/AuthRoute";
import LoginPage from "./pages/LoginPage";
import ChainDashboardPage from "./pages/ChainDashboardPage";
import DashboardPage from "./pages/DashboardPage";
import MenuVersionsPage from "./pages/menu/MenuVersionsPage";
import MenuIntakePage from "./pages/menu/MenuIntakePage";
import MenuValidatePage from "./pages/menu/MenuValidatePage";
import BomReviewPage from "./pages/menu/BomReviewPage";
import CalendarPage from "./pages/procurement/CalendarPage";
import PriceComparisonPage from "./pages/procurement/PriceComparisonPage";
import PurchaseOrdersPage from "./pages/procurement/PurchaseOrdersPage";
import InventoryPage from "./pages/inventory/InventoryPage";
import ReceivingPage from "./pages/inventory/ReceivingPage";
import WastePage from "./pages/inventory/WastePage";
import FloorPlanPage from "./pages/pos/FloorPlanPage";
import FloorPlanEditorPage from "./pages/pos/FloorPlanEditorPage";
import OrderEntryPage from "./pages/pos/OrderEntryPage";
import KitchenDisplayPage from "./pages/pos/KitchenDisplayPage";
import ShiftPage from "./pages/pos/ShiftPage";
import ShiftReportPage from "./pages/pos/ShiftReportPage";
import FinanceDashboardPage from "./pages/finance/FinanceDashboardPage";
import PnlPage from "./pages/finance/PnlPage";
import CashFlowPage from "./pages/finance/CashFlowPage";
import CogsVariancePage from "./pages/finance/CogsVariancePage";
import TimesheetPage from "./pages/staff/TimesheetPage";
import InvoiceInboxPage from "./pages/invoices/InvoiceInboxPage";
import InvoiceDetailPage from "./pages/invoices/InvoiceDetailPage";
import PayrollPage from "./pages/payroll/PayrollPage";
import VendorPaymentsPage from "./pages/payments/VendorPaymentsPage";
import TaxCalendarPage from "./pages/tax/TaxCalendarPage";
import TaxRemittancePage from "./pages/tax/TaxRemittancePage";
import OnboardingWizard from "./pages/onboarding/OnboardingWizard";
import OdooErpPage from "./pages/erp/OdooErpPage";
import SignupPage from "./pages/SignupPage";

const oshConfig = {
  content: restauroHelp,
  accentColor: "#0f172a",   // matches sidebar background (sb color)
  appName: "Restauro Help",
};

export default function App() {
  return (
    <BrowserRouter>
      <OshProvider config={oshConfig}>
        <AuthProvider>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/signup" element={<SignupPage />} />
            <Route element={<AuthRoute />}>
              <Route path="/" element={<ChainDashboardPage />} />
              <Route path="/onboarding" element={<OnboardingWizard />} />
            </Route>
            <Route element={<ProtectedRoute />}>
              <Route path="/dashboard" element={<DashboardPage />} />
              <Route path="/menu/versions" element={<MenuVersionsPage />} />
              <Route path="/menu/intake" element={<MenuIntakePage />} />
              <Route
                path="/menu/intake/:intakeId/validate"
                element={<MenuValidatePage />}
              />
              <Route
                path="/menu/versions/:versionId/bom"
                element={<BomReviewPage />}
              />
              <Route path="/procurement/calendar" element={<CalendarPage />} />
              <Route path="/procurement/prices" element={<PriceComparisonPage />} />
              <Route path="/procurement/pos" element={<PurchaseOrdersPage />} />
              <Route path="/inventory/live" element={<InventoryPage />} />
              <Route path="/inventory/receiving" element={<ReceivingPage />} />
              <Route path="/inventory/waste" element={<WastePage />} />
              <Route path="/pos/floor-plan" element={<FloorPlanPage />} />
              <Route path="/pos/floor-plan/editor" element={<FloorPlanEditorPage />} />
              <Route path="/pos/orders/:orderId" element={<OrderEntryPage />} />
              <Route path="/pos/kitchen" element={<KitchenDisplayPage />} />
              <Route path="/pos/shift" element={<ShiftPage />} />
              <Route path="/pos/shifts/:shiftId/report" element={<ShiftReportPage />} />
              <Route path="/finance/dashboard" element={<FinanceDashboardPage />} />
              <Route path="/finance/pnl" element={<PnlPage />} />
              <Route path="/finance/cash-flow" element={<CashFlowPage />} />
              <Route path="/finance/cogs-variance" element={<CogsVariancePage />} />
              <Route path="/staff/timesheets" element={<TimesheetPage />} />
              <Route path="/invoices" element={<InvoiceInboxPage />} />
              <Route path="/invoices/:invoiceId" element={<InvoiceDetailPage />} />
              <Route path="/payroll" element={<PayrollPage />} />
              <Route path="/payments/vendor" element={<VendorPaymentsPage />} />
              <Route path="/tax/calendar" element={<TaxCalendarPage />} />
              <Route path="/tax/remittance" element={<TaxRemittancePage />} />
              <Route path="/erp" element={<OdooErpPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </AuthProvider>
      </OshProvider>
    </BrowserRouter>
  );
}
