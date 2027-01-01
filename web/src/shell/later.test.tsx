import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { later } from "./later";

const Real = ({ word }: { word: string }) => <h1 tabIndex={-1}>The real page, {word}</h1>;
afterEach(cleanup);

describe("a page that loads when it is opened", () => {
  it("shows its name, then the page, and gives the page's heading the focus", async () => {
    const Page = later<{ word: string }>("Research", async () => ({ default: Real }));
    render(<main><Page word="one" /></main>);
    screen.getByRole("heading", { name: "Research" }).focus();
    const heading = await screen.findByRole("heading", { name: "The real page, one" });
    // The focus moves just after the heading appears.
    await waitFor(() => expect(heading).toHaveFocus());
  });

  it("takes no focus from someone who has moved on, and is there at once the second time", async () => {
    const load = vi.fn(async () => ({ default: Real })), Page = later<{ word: string }>("Research", load);
    const first = render(<><button type="button">Menu</button><main><Page word="one" /></main></>);
    screen.getByRole("button", { name: "Menu" }).focus();
    await screen.findByRole("heading", { name: "The real page, one" });
    expect(screen.getByRole("button", { name: "Menu" })).toHaveFocus();
    first.unmount();
    render(<main><Page word="two" /></main>);
    expect(screen.getByRole("heading", { name: "The real page, two" })).toBeInTheDocument();
    expect(load).toHaveBeenCalledTimes(1);
  });

  it("says so when the script does not arrive, and tries again when asked", async () => {
    const load = vi.fn().mockRejectedValueOnce(new Error("offline")).mockResolvedValue({ default: Real }), Page = later<{ word: string }>("Research", load);
    render(<main><Page word="one" /></main>);
    await userEvent.click(await screen.findByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("heading", { name: "The real page, one" })).toBeInTheDocument();
  });

  it("offers a fresh page when the script is still missing after a second try", async () => {
    const Page = later<{ word: string }>("Research", vi.fn().mockRejectedValue(new Error("404")));
    render(<main><Page word="one" /></main>);
    const again = await screen.findByRole("button", { name: "Try again" });
    expect(screen.queryByRole("button", { name: "Reload the page" })).not.toBeInTheDocument();
    await userEvent.click(again);
    expect(await screen.findByRole("button", { name: "Reload the page" })).toBeInTheDocument();
  });
});
