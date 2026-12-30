import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { wordsFor } from "../caseWords";
import fixtures from "../test/demoFixtures.json";
import type { CaseItem, Investigation } from "../types";
import Behaviour from "./Behaviour";

const item = { ...fixtures.case, context: "IEEE-CIS historical replay" } as unknown as CaseItem;
const saved = fixtures.investigation as unknown as Investigation;
const show = (ratio: number | null, history: Partial<Investigation["card_history"]> = {}) => render(<Behaviour item={item} words={wordsFor("historical")} hot={null} onHot={() => {}}
  investigation={{ ...saved, card_history: { ...saved.card_history, ...history }, behaviour: [
    { key: "card1_prior_count", label: "", value: 4, missing: false, source: "model_input", inputs: [] },
    ...(ratio === null ? [] : [{ key: "amount_vs_card1_average", label: "", value: ratio, missing: false, source: "derived", inputs: [] }]),
  ] as Investigation["behaviour"] }} />);
const tile = (name: string) => screen.getByRole("heading", { level: 3, name }).parentElement!;

afterEach(cleanup);

describe("behaviour", () => {
  it("never shows a small known ratio as zero or as missing", () => {
    show(0.03); expect(tile("Against the group’s average")).toHaveTextContent("0.03×"); cleanup();
    show(0); expect(tile("Against the group’s average")).toHaveTextContent("Under 0.01×");
    expect(tile("Against the group’s average")).not.toHaveTextContent("Missing"); cleanup();
    show(null); expect(tile("Against the group’s average")).toHaveTextContent("Missing");
  });

  it("does not count payments when the card group itself is missing", () => {
    show(null, { available: false, total_earlier: 0, items: [] });
    expect(tile("In the last hour")).toHaveTextContent("Missing");
    expect(tile("In the last hour")).not.toHaveTextContent("0");
  });

  it("names the dashed circle only when it is drawn", () => {
    show(2); expect(screen.getByText(/dashed circle/i)).toBeInTheDocument(); cleanup();
    show(0.5); expect(screen.queryByText(/dashed circle/i)).not.toBeInTheDocument();
  });
});
