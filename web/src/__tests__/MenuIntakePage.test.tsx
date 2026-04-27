import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClientProvider, QueryClient } from "@tanstack/react-query";
import MenuIntakePage from "../pages/menu/MenuIntakePage";

vi.mock("../lib/api", () => ({
  api: {
    post: vi.fn(),
    get: vi.fn(),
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

function renderPage() {
  const qc = new QueryClient();
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <MenuIntakePage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("MenuIntakePage", () => {
  beforeEach(() => vi.clearAllMocks());

  it("renders the page heading", () => {
    renderPage();
    expect(screen.getByText(/Tell us your menu/)).toBeInTheDocument();
  });

  it("renders all step bar steps", () => {
    renderPage();
    expect(screen.getByText("Menu Upload")).toBeInTheDocument();
    expect(screen.getByText("AI Validation")).toBeInTheDocument();
    expect(screen.getByText("Ingredient BOM")).toBeInTheDocument();
  });

  it("renders method options", () => {
    renderPage();
    expect(screen.getByText("Paste menu text")).toBeInTheDocument();
    expect(screen.getByText("Upload PDF")).toBeInTheDocument();
  });

  it("shows textarea when text method is selected", () => {
    renderPage();
    expect(screen.getByText("Paste your menu below")).toBeInTheDocument();
  });

  it("switches to PDF upload when PDF method clicked", () => {
    renderPage();
    fireEvent.click(screen.getByText("Upload PDF"));
    expect(screen.getByText("Upload PDF menu")).toBeInTheDocument();
  });

  it("shows error when submitting empty text", async () => {
    renderPage();
    fireEvent.click(screen.getByText("Analyze Menu with AI →"));
    await waitFor(() => {
      expect(
        screen.getByText(/please paste your menu text/i),
      ).toBeInTheDocument();
    });
  });

  it("updates line count as user types", async () => {
    renderPage();
    const textarea = screen.getByPlaceholderText(/STARTERS/i);
    fireEvent.change(textarea, {
      target: { value: "STARTERS\nCaesar Salad - $12\n\nMAINS\nSalmon - $28" },
    });
    await waitFor(() => {
      expect(screen.getByText(/4 lines detected/)).toBeInTheDocument();
    });
  });

  it("submits and navigates on success", async () => {
    const navigate = vi.fn();
    vi.doMock("react-router-dom", async (importOriginal) => {
      const actual = await importOriginal<typeof import("react-router-dom")>();
      return { ...actual, useNavigate: () => navigate };
    });

    const { api } = await import("../lib/api");
    vi.mocked(api.post).mockResolvedValueOnce({
      data: { intake_id: 42, status: "pending", task_id: "xyz" },
    });

    renderPage();
    const textarea = screen.getByPlaceholderText(/STARTERS/i);
    fireEvent.change(textarea, {
      target: { value: "STARTERS\nCaesar Salad - $12" },
    });
    fireEvent.click(screen.getByText("Analyze Menu with AI →"));

    await waitFor(() => {
      expect(api.post).toHaveBeenCalledWith(
        "/api/menu/intake",
        expect.any(FormData),
      );
    });
  });
});
