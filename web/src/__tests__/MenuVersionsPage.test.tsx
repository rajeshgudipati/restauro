import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider, QueryClient } from "@tanstack/react-query";
import MenuVersionsPage from "../pages/menu/MenuVersionsPage";
import { AuthProvider } from "../hooks/useAuth";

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
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>
          <MenuVersionsPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("MenuVersionsPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows empty state when no versions", async () => {
    const { api } = await import("../lib/api");
    vi.mocked(api.get).mockResolvedValueOnce({ data: [] });

    renderPage();
    await waitFor(() => {
      expect(screen.getByText("No menu versions yet")).toBeInTheDocument();
    });
  });

  it("renders version cards when versions exist", async () => {
    const { api } = await import("../lib/api");
    vi.mocked(api.get).mockResolvedValueOnce({
      data: [
        { id: 1, name: "Spring 2026", status: "active", restaurant_id: 1 },
        { id: 2, name: "Summer Draft", status: "draft", restaurant_id: 1 },
      ],
    });

    renderPage();
    await waitFor(() => {
      expect(screen.getByText("Spring 2026")).toBeInTheDocument();
      expect(screen.getByText("Summer Draft")).toBeInTheDocument();
    });
  });

  it("shows ACTIVE badge for active version", async () => {
    const { api } = await import("../lib/api");
    vi.mocked(api.get).mockResolvedValueOnce({
      data: [{ id: 1, name: "Spring 2026", status: "active", restaurant_id: 1 }],
    });

    renderPage();
    await waitFor(() => {
      expect(screen.getByText("🟢 ACTIVE")).toBeInTheDocument();
    });
  });

  it("shows Activate button for draft versions", async () => {
    const { api } = await import("../lib/api");
    vi.mocked(api.get).mockResolvedValueOnce({
      data: [{ id: 2, name: "Summer Draft", status: "draft", restaurant_id: 1 }],
    });

    renderPage();
    await waitFor(() => {
      expect(screen.getByText("Activate")).toBeInTheDocument();
    });
  });
});
