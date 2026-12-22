import "@testing-library/jest-dom/vitest";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import RunSummary from "./RunSummary";

const replay = { replay_id: "prepared-replay", replay_key: "key", replay_kind: "full" as const,
  declared_start_day: 102, declared_end_day: 140, expected_day_count: 39, expected_event_count: 100,
  expected_scored_row_count: 100, intake_sealed: true, playback_cursor: 25,
  replay_state: "active", context: "IEEE-CIS historical replay" };

describe("Run Summary", () => {
  it("shows durable replay fields and does not invent unavailable results", () => {
    render(<RunSummary replay={replay} summary={null} loading={false} error={null} missedPage={null} />);
    expect(screen.getByRole("heading", { name: "Run Summary" })).toBeInTheDocument();
    expect(screen.getByText("prepared-replay")).toBeInTheDocument();
    expect(screen.getByText("25 of 100 events persisted")).toBeInTheDocument();
    expect(screen.getAllByText("Unavailable")).toHaveLength(3);
    expect(screen.getByText(/Only values supplied by the replay APIs are shown/)).toBeInTheDocument();
  });
  it("uses persisted replay-wide counts instead of the current queue page", () => {
    render(<RunSummary replay={replay} summary={{ replay_id: replay.replay_id,
      replay_state: "active", playback_cursor: 25, expected_event_count: 100,
      released_cases: 62, decisions_recorded: 3, outcomes_revealed: 2,
      completed_at: null }} loading={false} error={null} missedPage={null} />);
    expect(screen.getByText("62")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
    expect(screen.getByText("2")).toBeInTheDocument();
    expect(screen.queryByText("Unavailable")).not.toBeInTheDocument();
  });
});
