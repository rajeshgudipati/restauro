import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider } from "./hooks/useAuth";
import ProtectedRoute from "./components/ProtectedRoute";
import LoginPage from "./pages/LoginPage";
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

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<ProtectedRoute />}>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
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
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
