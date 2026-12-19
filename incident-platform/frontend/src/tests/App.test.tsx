import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../App";

afterEach(() => {
  vi.restoreAllMocks();
});

describe("App (Phase 1 status shell)", () => {
  it("renders live backend health response without mock data", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          status: "ok",
          platform: "the platform",
          phase: 1,
          request_id: "test-req-id-123",
          llm_provider: "none",
          database_status: "not_configured_in_phase_1",
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      )
    );

    render(<App />);

    expect(
      screen.getByRole("heading", { name: "the platform" })
    ).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText("ok")).toBeInTheDocument();
    });
    expect(screen.getByText("not_configured_in_phase_1")).toBeInTheDocument();
    expect(screen.getByText("test-req-id-123")).toBeInTheDocument();
    expect(screen.getByText("none")).toBeInTheDocument();
  });

  it("displays an explicit error state when the backend is unreachable", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(
      new Error("Failed to fetch")
    );

    render(<App />);

    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeInTheDocument();
    });
    expect(screen.getByText("Backend unavailable")).toBeInTheDocument();
    expect(screen.getByText("Failed to fetch")).toBeInTheDocument();
  });
});
