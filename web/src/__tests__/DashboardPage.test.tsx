import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider, QueryClient } from "@tanstack/react-query";
import DashboardPage from "../pages/DashboardPage";

vi.mock("../hooks/useAuth", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../hooks/useAuth")>();
  return {
    ...actual,
    useAuth: () => ({
      user: { user_id: 1, login: "owner@test", name: "Jane Doe", role: "owner" },
      isLoading: false,
      login: vi.fn(),
      logout: vi.fn(),
    }),
  };
});

function renderPage() {
  const qc = new QueryClient();
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <DashboardPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("DashboardPage", () => {
  it("renders greeting with user name", () => {
    renderPage();
    expect(screen.getAllByText(/Jane Doe/).length).toBeGreaterThan(0);
  });

  it("renders KPI cards", () => {
    renderPage();
    expect(screen.getAllByText("Menu Versions").length).toBeGreaterThan(0);
    expect(screen.getByText("Pending Intakes")).toBeInTheDocument();
    expect(screen.getByText("Active Menu")).toBeInTheDocument();
  });

  it("renders quick action links", () => {
    renderPage();
    expect(screen.getByText("Upload a new menu")).toBeInTheDocument();
    expect(screen.getByText("Manage menu versions")).toBeInTheDocument();
  });
});
