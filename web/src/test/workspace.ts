import { screen, waitFor } from "@testing-library/react";
import { expect } from "vitest";

// The queue shows an amount, not a transaction number, so tests find a payment by its data attribute.
export const queryQueueButton = (transaction: number) => document.querySelector<HTMLButtonElement>(`.queue button[data-transaction="${transaction}"]`);
export function queueButton(transaction: number) {
  const button = queryQueueButton(transaction);
  if (!button) throw new Error(`Payment ${transaction} is not in the queue.`);
  return button;
}
export const findQueueButton = (transaction: number) => waitFor(() => queueButton(transaction));

/** The transaction number of the payment whose evidence is open, or null. */
export function openPayment() {
  const number = document.querySelector<HTMLElement>(".sheet")?.dataset.transaction;
  return number ? Number(number) : null;
}
export const findOpenPayment = (transaction: number) => waitFor(() => expect(openPayment()).toBe(transaction));

/** The decision can be written: the saved state was read, and there is none yet. */
export const findDecisionForm = () => waitFor(() => expect(screen.getByLabelText("Reason")).toBeEnabled());
export const findReceipt = () => screen.findByRole("group", { name: "Recorded decision" });
export const queryReceipt = () => screen.queryByRole("group", { name: "Recorded decision" });

/** The playback line, such as "100 of 200 payments played". */
export const playedLine = () => document.querySelector(".play > p")?.textContent ?? "";
export const findPlayed = (played: number, all: number) => waitFor(() => expect(playedLine()).toBe(`${played} of ${all} payments played`));
