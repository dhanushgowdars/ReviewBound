import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../api";
import Overview from "./Overview";

vi.mock("../api", () => ({
  getPolicyLabEvaluation: vi.fn(),
  listTestModeEvidence: vi.fn(),
}));

afterEach(cleanup);

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(api.getPolicyLabEvaluation).mockResolvedValue({
    release_id: "p4-t6-development-validation-v1",
    cells: [
      { ranker_id: "historical_amount_rule", capacity: "0.01", reviewed: 1143, tp: 65, fp: 1078 },
      { ranker_id: "lightgbm_selected_626", capacity: "0.01", reviewed: 1143, tp: 542, fp: 601,
        precision: { point: 542 / 1143 }, recall: { point: 542 / 4551 } },
    ] as never,
  } as never);
  vi.mocked(api.listTestModeEvidence).mockResolvedValue({
    total: 2, limit: 5, offset: 0, items: [{ event_type: "payment.captured", evidence_source: "provider_test_mode" }] as never,
  });
});

describe("premium overview", () => {
  it("renders only API-backed release and provider evidence", async () => {
    render(<Overview onNavigate={vi.fn()} />);
    await screen.findByText("2 stored events in the trusted provider scope.");
    await userEvent.setup().click(screen.getByText("Technical release identity"));
    expect(screen.getByText("p4-t6-development-validation-v1")).toBeInTheDocument();
    expect(screen.getByText("2 stored events in the trusted provider scope.")).toBeInTheDocument();
    expect(screen.getByText("payment.captured")).toBeInTheDocument();
    expect(screen.getByText("1,143")).toBeInTheDocument();
    expect(screen.getByText("Final-test labels closed")).toBeInTheDocument();
  });

  it("makes unavailable API state explicit instead of inventing activity", async () => {
    vi.mocked(api.getPolicyLabEvaluation).mockRejectedValue(new Error("release unavailable"));
    vi.mocked(api.listTestModeEvidence).mockRejectedValue(new Error("evidence unavailable"));
    render(<Overview onNavigate={vi.fn()} />);
    expect(await screen.findAllByText("Unavailable")).toHaveLength(2);
    expect(screen.getByText("Development-validation metrics unavailable. No values are inferred.")).toBeInTheDocument();
    expect(screen.getByText("Provider evidence is unavailable. No activity is inferred.")).toBeInTheDocument();
  });
});
