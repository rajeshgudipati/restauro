import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Routes, Route } from "react-router-dom";
import { QueryClientProvider, QueryClient } from "@tanstack/react-query";
import ProtectedRoute from "../components/ProtectedRoute";

vi.mock("../hooks/useAuth", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../hooks/useAuth")>();
  return { ...actual, useAuth: vi.fn() };
});

async function setup(user: null | object, isLoading = false) {
  const { useAuth } = await import("../hooks/useAuth");
  vi.mocked(useAuth).mockReturnValue({
    user: user as never,
    isLoading,
    login: vi.fn(),
    logout: vi.fn(),
  });
}

function renderRoute() {
  const qc = new QueryClient();
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={["/protected"]}>
        <Routes>
          <Route element={<ProtectedRoute />}>
            <Route path="/protected" element={<div>Protected Content</div>} />
          </Route>
          <Route path="/login" element={<div>Login Page</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("ProtectedRoute", () => {
  it("shows protected content when user is logged in", async () => {
    await setup({ user_id: 1, name: "Jane", role: "owner" });
    renderRoute();
    expect(screen.getByText("Protected Content")).toBeInTheDocument();
  });

  it("redirects to login when no user", async () => {
    await setup(null);
    renderRoute();
    expect(screen.getByText("Login Page")).toBeInTheDocument();
    expect(screen.queryByText("Protected Content")).not.toBeInTheDocument();
  });

  it("shows loading spinner while loading", async () => {
    await setup(null, true);
    renderRoute();
    expect(screen.getByText("Loading…")).toBeInTheDocument();
  });
});
