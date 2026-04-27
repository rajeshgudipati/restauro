import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { QueryClientProvider, QueryClient } from "@tanstack/react-query";
import MenuValidatePage from "../pages/menu/MenuValidatePage";

vi.mock("../lib/api", () => ({
  api: {
    get: vi.fn(),
    post: vi.fn(),
    interceptors: {
      request: { use: vi.fn() },
      response: { use: vi.fn() },
    },
  },
}));

vi.mock("react-router-dom", async (importOriginal) => {
  const actual = await importOriginal<typeof import("react-router-dom")>();
  return { ...actual, useNavigate: () => vi.fn() };
});

function renderPage(intakeId = "42") {
  const qc = new QueryClient();
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[`/menu/intake/${intakeId}/validate`]}>
        <Routes>
          <Route
            path="/menu/intake/:intakeId/validate"
            element={<MenuValidatePage />}
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("MenuValidatePage", () => {
  beforeEach(() => vi.clearAllMocks());

  it("renders heading", () => {
    renderPage();
    expect(
      screen.getByText(/Claude reviewed your menu/),
    ).toBeInTheDocument();
  });

  it("shows polling state while status is pending", async () => {
    const { api } = await import("../lib/api");
    vi.mocked(api.get).mockResolvedValue({
      data: { intake_id: 42, status: "pending" },
    });

    renderPage();
    await waitFor(() => {
      expect(screen.getByText(/Claude is reviewing your menu/)).toBeInTheDocument();
    });
  });

  it("shows validation results when status is validated", async () => {
    const { api } = await import("../lib/api");
    vi.mocked(api.get)
      .mockResolvedValueOnce({ data: { intake_id: 42, status: "validated" } })
      .mockResolvedValueOnce({
        data: {
          intake_id: 42,
          status: "validated",
          score: 85,
          flags: [
            { level: "warning", field: "Steak Tartare.allergens", message: "Missing allergen label" },
          ],
        },
      });

    renderPage();
    await waitFor(() => {
      expect(screen.getByText("Missing allergen label")).toBeInTheDocument();
    });
    expect(screen.getByText("85")).toBeInTheDocument();
  });

  it("shows error state when status is failed", async () => {
    const { api } = await import("../lib/api");
    vi.mocked(api.get).mockResolvedValue({
      data: { intake_id: 42, status: "failed", failure_reason: "Parse error" },
    });

    renderPage();
    await waitFor(() => {
      expect(screen.getByText("Parse error")).toBeInTheDocument();
    });
  });

  it("shows all-clear message when no flags", async () => {
    const { api } = await import("../lib/api");
    vi.mocked(api.get)
      .mockResolvedValueOnce({ data: { intake_id: 42, status: "validated" } })
      .mockResolvedValueOnce({
        data: {
          intake_id: 42,
          status: "validated",
          score: 100,
          flags: [],
        },
      });

    renderPage();
    await waitFor(() => {
      expect(screen.getByText("All checks passed")).toBeInTheDocument();
    });
  });
});
