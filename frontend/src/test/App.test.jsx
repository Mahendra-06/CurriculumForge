import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider } from "../features/auth/AuthContext";
import { ToastProvider } from "../components/ToastContext";
import { LandingPage } from "../features/auth/LandingPage";
import { AuthPage } from "../features/auth/AuthPage";
import { NewCoursePage } from "../features/courses/NewCoursePage";

function renderWithProviders(ui) {
  const qc = new QueryClient();
  return render(
    <QueryClientProvider client={qc}>
      <AuthProvider>
        <ToastProvider>
          <MemoryRouter>{ui}</MemoryRouter>
        </ToastProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}

describe("Frontend core pages", () => {
  it("renders landing page headline and CTA", () => {
    renderWithProviders(<LandingPage />);
    expect(
      screen.getByText(/Design complete, outcome-aligned curricula in under a minute/i)
    ).toBeInTheDocument();
  });

  it("renders login, register tabs, and role toggle on AuthPage", () => {
    renderWithProviders(<AuthPage />);
    expect(screen.getByRole("button", { name: /Educator/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Student/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Create account/i })).toBeInTheDocument();
    expect(screen.getByLabelText(/Email/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/Password/i)).toBeInTheDocument();
  });

  it("renders Stage 1 Quick Brief without validation errors on first load", () => {
    renderWithProviders(<NewCoursePage />);
    expect(screen.getByLabelText(/Course title/i)).toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.queryByText(/Course title must be at least/i)).not.toBeInTheDocument();
  });
});
