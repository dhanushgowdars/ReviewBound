import "@testing-library/jest-dom/vitest";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it } from "vitest";
import { useAnswer } from "./answer";

interface Wait { name: string; signal: AbortSignal; give: (value: string) => void; fail: () => void }
let waits: Wait[] = [];
const ask = (name: string) => (signal: AbortSignal) => new Promise<string>((give, reject) => { waits.push({ name, signal, give, fail: () => reject(new Error("lost")) }); });

function View({ about, part }: { about: string | null; part: number }) {
  const { data, error, loading, retry } = useAnswer<string>(about, part, ask(`${about} ${part}`));
  return <main><h1>Page</h1><section><h2>Missed</h2><p data-testid="data">{data ?? "none"}</p><p data-testid="state">{error ? "failed" : loading ? "loading" : "settled"}</p>{Boolean(error) && <button type="button" onClick={retry}>Try again</button>}</section></main>;
}
const data = () => screen.getByTestId("data").textContent, state = () => screen.getByTestId("state").textContent;
const settle = (index: number, value: string) => act(async () => waits[index].give(value));
afterEach(() => { cleanup(); waits = []; });

describe("one answer of the server for a view", () => {
  it("never shows a late answer of another run, in the same mounted view", async () => {
    const { rerender } = render(<View about="run-a" part={0} />);
    await act(async () => {});
    rerender(<View about="run-b" part={0} />);
    await act(async () => {});
    expect(waits.map((wait) => wait.name)).toEqual(["run-a 0", "run-b 0"]);
    expect(waits[0].signal.aborted).toBe(true);
    await settle(1, "missed of b");
    await settle(0, "missed of a");
    expect(data()).toBe("missed of b");
  });

  it("shows nothing of the old run while the new one loads", async () => {
    const { rerender } = render(<View about="run-a" part={0} />);
    await act(async () => {});
    await settle(0, "missed of a");
    rerender(<View about="run-b" part={0} />);
    expect(data()).toBe("none");
    expect(state()).toBe("loading");
  });

  it("keeps the last asked page when answers arrive out of order", async () => {
    const { rerender } = render(<View about="run-a" part={1} />);
    for (const part of [2, 3]) { await act(async () => {}); rerender(<View about="run-a" part={part} />); }
    await act(async () => {});
    await settle(2, "page 3");
    await settle(0, "page 1");
    await settle(1, "page 2");
    expect(data()).toBe("page 3");
    expect(state()).toBe("settled");
  });

  it("asks again after a failure, and the focus moves from the button to its heading", async () => {
    render(<View about="run-a" part={0} />);
    await act(async () => {});
    await act(async () => waits[0].fail());
    expect(state()).toBe("failed");
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(screen.getByRole("heading", { name: "Missed" })).toHaveFocus();
    await settle(1, "now here");
    expect(data()).toBe("now here");
  });
});
