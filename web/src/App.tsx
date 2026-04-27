import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider } from "./hooks/useAuth";
import ProtectedRoute from "./components/ProtectedRoute";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import MenuVersionsPage from "./pages/menu/MenuVersionsPage";
import MenuIntakePage from "./pages/menu/MenuIntakePage";
import MenuValidatePage from "./pages/menu/MenuValidatePage";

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
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
