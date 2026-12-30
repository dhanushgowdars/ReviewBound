// The words and number forms of the workspace. The synthetic demo and the historical run share one
// screen, so everything that differs between them is here: no demo word names the dataset, its model
// or fraud, and no historical word speaks of points, rupees or "this card".
import * as icons from "./shell/icons";
import type { Icon } from "./shell/icons";
import type { BehaviourItem, CaseItem, Contribution, DecisionAction, InvestigationFact, PermittedFacts } from "./types";
import { capital, clock, count, rupees, signed } from "./visuals/format";

export type FactValue = string | number | null;

export interface CaseWords {
  kind: "demo" | "historical";
  amount: (value: number | null) => string;
  score: (value: number) => string;
  /** "Score" with "points", or "Ranking score" with no unit. */
  scoreName: string;
  scoreUnit: string;
  change: (value: number) => string;
  /** The card, as far as the source knows one. */
  card: string;
  partName: (part: Contribution) => string;
  partShort: (part: Contribution) => string;
  partIcon: (part: Contribution) => Icon;
  partDetail: (part: Contribution, item: CaseItem) => string;
  sentence: (part: Contribution, item: CaseItem) => string;
  factName: (field: keyof PermittedFacts, label: string) => string;
  factValue: (field: keyof PermittedFacts, value: FactValue) => string;
  outcomeName: string;
  outcomeLead: string;
  outcome: (value: 0 | 1) => string;
  compare: string;
}

export const ACTIONS: { value: DecisionAction; verb: string; help: string; icon: Icon }[] = [
  { value: "dismiss", verb: "Dismiss", help: "No further review is needed", icon: icons.Prohibit },
  { value: "investigate", verb: "Investigate", help: "It needs a closer look", icon: icons.MagnifyingGlass },
  { value: "escalate", verb: "Escalate", help: "It needs a senior reviewer", icon: icons.ArrowUp },
];
export const actionOf = (value: DecisionAction) => ACTIONS.find((action) => action.value === value)!;
export const NOT_AN_ACTION = "This records your judgement in ReviewBound. It does not contact anyone, start an outside investigation or change the payment.";
export const REASON_LIMIT = 2000;

const PRODUCTS: Record<string, Icon> = {
  Electronics: icons.DeviceMobile, Travel: icons.AirplaneTilt, Groceries: icons.ShoppingCart,
  Dining: icons.ForkKnife, Fashion: icons.TShirt, Home: icons.Armchair, Bills: icons.Invoice,
};
/** The dataset's product codes have no published meaning, so they share one plain icon. */
export const productIcon = (product: string | null): Icon => PRODUCTS[product ?? ""] ?? icons.Receipt;

const missingText = "Missing";
const missing = (part: Contribution) => part.missing || part.actual_value === null;

const DEMO_PARTS: Record<string, { name: string; short: string; icon: Icon }> = {
  amount_vs_usual: { name: "Amount against usual", short: "Vs usual", icon: icons.ChartLineUp },
  recent_payments: { name: "Recent activity", short: "Last hour", icon: icons.Pulse },
  region: { name: "Billing region", short: "Region", icon: icons.MapPin },
  amount_size: { name: "Payment size", short: "Amount", icon: icons.Receipt },
  email_match: { name: "Email providers", short: "Emails", icon: icons.EnvelopeSimple },
  time_of_day: { name: "Time of day", short: "Time", icon: icons.Clock },
  card_history: { name: "Card history", short: "History", icon: icons.CreditCard },
};

export const isFirstTime = (value: FactValue) => /first/i.test(String(value));

function demoDetail(part: Contribution, item: CaseItem): string {
  const value = part.actual_value;
  if (missing(part)) return "The value is missing";
  switch (part.group) {
    case "amount_vs_usual": return `${value} times this card’s usual amount`;
    case "amount_size": return rupees(Number(value));
    case "recent_payments": return `${value} earlier ${Number(value) === 1 ? "payment" : "payments"} in the last hour`;
    case "card_history": return `${value} earlier ${Number(value) === 1 ? "payment" : "payments"} on this card`;
    case "region": return isFirstTime(value) ? "Not used by this card before" : "Used by this card before";
    case "email_match": return /diff/i.test(String(value)) ? "Payer and receiver differ" : "Payer and receiver match";
    case "time_of_day": return `Made at ${clock(item.transaction_dt)}`;
    default: return String(value);
  }
}

export const demoWords: CaseWords = {
  kind: "demo",
  amount: rupees,
  score: (value) => count(value),
  scoreName: "Score",
  scoreUnit: "points",
  change: signed,
  card: "this card",
  partName: (part) => DEMO_PARTS[part.group]?.name ?? part.display_name,
  partShort: (part) => DEMO_PARTS[part.group]?.short ?? part.display_name,
  partIcon: (part) => DEMO_PARTS[part.group]?.icon ?? icons.Info,
  partDetail: demoDetail,
  sentence: (part) => {
    const points = part.contribution, size = Math.abs(points), unit = size === 1 ? "point" : "points";
    return `${part.display_name}: ${missing(part) ? "missing" : part.actual_value}. ${points > 0
      ? `That added ${size} ${unit}.` : points < 0 ? `That took away ${size} ${unit}.` : "That changed nothing."}`;
  },
  factName: (_field, label) => label,
  factValue: (field, value) => {
    if (value === null) return missingText;
    if (field === "TransactionAmt") return rupees(Number(value));
    const text = String(value).replace(/^DEMO-(CARD|REGION)-/, (_, kind: string) => `Demo ${kind.toLowerCase()} `);
    return /^[a-z]+$/.test(text) ? capital(text) : text;
  },
  outcomeName: "Invented outcome",
  outcomeLead: "Invented outcome",
  outcome: (value) => (value === 1 ? "Problem" : "No problem"),
  compare: "Compare it with the invented outcome. It is not a grade.",
};

const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const dollars = (value: number | null) => (value === null ? missingText : usd.format(value));
/** At most three decimals. A score too small for that says so. */
const rankingScore = (value: number) => (value > 0 && value < 0.001 ? "under 0.001" : value.toFixed(3));
const modelChange = (value: number) => {
  const text = Math.abs(value).toFixed(2);
  return Number(text) === 0 ? (value === 0 ? "0" : value > 0 ? "+0.00" : "−0.00") : `${value > 0 ? "+" : "−"}${text}`;
};

const DATASET_FACTS: Record<keyof PermittedFacts, { name: string; short: string }> = {
  TransactionAmt: { name: "Amount", short: "Amount" },
  ProductCD: { name: "Product code", short: "Product" },
  card1: { name: "Masked card group", short: "Card group" },
  card2: { name: "Masked card field 2", short: "Card field 2" },
  card3: { name: "Masked card field 3", short: "Card field 3" },
  card4: { name: "Masked card field 4", short: "Card field 4" },
  card5: { name: "Masked card field 5", short: "Card field 5" },
  card6: { name: "Masked card field 6", short: "Card field 6" },
  addr1: { name: "Masked address field 1", short: "Address 1" },
  addr2: { name: "Masked address field 2", short: "Address 2" },
  P_emaildomain: { name: "Payer email domain", short: "Payer email" },
  R_emaildomain: { name: "Receiver email domain", short: "Receiver" },
};
const DATASET_HISTORY: Record<string, { name: string; short: string }> = {
  card1_prior_count: { name: "Earlier payments, same masked card group", short: "Group count" },
  card1_prior_mean_amount: { name: "Average earlier amount, same masked card group", short: "Group average" },
  proxy_prior_count: { name: "Earlier payments, same card group, address and email", short: "Match count" },
  proxy_prior_mean_amount: { name: "Average earlier amount, same card group, address and email", short: "Match average" },
};
const datasetPart = (group: string) => DATASET_HISTORY[group] ?? DATASET_FACTS[group as keyof PermittedFacts];

function datasetIcon(group: string): Icon {
  if (group === "TransactionAmt") return icons.Receipt;
  if (group.includes("mean_amount")) return icons.ChartLineUp;
  if (group.includes("prior_count")) return icons.ClockCounterClockwise;
  if (group.startsWith("card")) return icons.CreditCard;
  if (group.startsWith("addr")) return icons.MapPin;
  if (group.includes("email")) return icons.EnvelopeSimple;
  return icons.Info;
}

function datasetDetail(part: Contribution): string {
  const value = part.actual_value;
  if (missing(part)) return "The value is missing";
  if (part.group === "TransactionAmt" || part.group.includes("mean_amount")) return dollars(Number(value));
  if (part.group.includes("prior_count")) return `${count(Number(value))} earlier`;
  return String(value);
}

export const historicalWords: CaseWords = {
  kind: "historical",
  amount: dollars,
  score: rankingScore,
  scoreName: "Ranking score",
  scoreUnit: "",
  change: modelChange,
  card: "this masked card group",
  partName: (part) => datasetPart(part.group)?.name ?? part.display_name,
  partShort: (part) => datasetPart(part.group)?.short ?? part.display_name,
  partIcon: (part) => datasetIcon(part.group),
  partDetail: datasetDetail,
  sentence: (part) => {
    const change = part.contribution;
    return `${datasetPart(part.group)?.name ?? part.display_name}: ${missing(part) ? "missing" : datasetDetail(part)}. ${
      change === 0 ? "It changed nothing." : `It ${change > 0 ? "raised" : "lowered"} the model’s total by ${Math.abs(change).toFixed(3)}.`}`;
  },
  factName: (field) => DATASET_FACTS[field].name,
  factValue: (field, value) => {
    if (value === null) return missingText;
    return field === "TransactionAmt" ? dollars(Number(value)) : String(value);
  },
  outcomeName: "Recorded outcome",
  outcomeLead: "Recorded in the dataset as",
  outcome: (value) => (value === 1 ? "Fraud" : "Not fraud"),
  compare: "Compare it with the dataset’s own record. It is not a grade.",
};

export const wordsFor = (kind: "demo" | "historical"): CaseWords => (kind === "demo" ? demoWords : historicalWords);

/** What raised the score first, then what changed nothing, then what lowered it. */
export const orderedParts = (parts: Contribution[]) => [...parts].sort((a, b) => (
  Math.sign(b.contribution) - Math.sign(a.contribution) || Math.abs(b.contribution) - Math.abs(a.contribution)));

export function ago(seconds: number): string {
  const minutes = Math.round(seconds / 60), hours = Math.floor(minutes / 60), days = Math.floor(hours / 24);
  if (minutes < 1) return "Under a minute before";
  if (minutes < 60) return `${minutes} min before`;
  if (hours < 48) return minutes % 60 ? `${hours} h ${minutes % 60} min before` : `${hours} h before`;
  return `${days} days before`;
}

const saved = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
/** A saved time in the reader's own time zone, such as "29 Dec 2026, 19:32". */
export const savedAt = (iso: string) => {
  const time = new Date(iso);
  return Number.isNaN(time.getTime()) ? iso : saved.format(time);
};

/** How many payments the day had, from the saved selection note. Null when the note does not say. */
export function dayPayments(selectionReason: string): number | null {
  const found = /from ([\d,]+) transactions/.exec(selectionReason);
  return found ? Number(found[1].replace(/,/g, "")) : null;
}

export const behaviourValue = (items: BehaviourItem[], key: string) => items.find((item) => item.key === key)?.value ?? null;

/** Facts without the investigation answer: a null that the source does not list as missing was never kept. */
export function savedFacts(item: CaseItem): InvestigationFact[] {
  return (Object.keys(DATASET_FACTS) as (keyof PermittedFacts)[]).map((field) => {
    const value = item.permitted_facts[field];
    return { field, label: DEMO_FACT_NAMES[field], value,
      status: value !== null ? "present" : item.missing_fields.includes(field) ? "missing" : "not_recorded" };
  });
}
const DEMO_FACT_NAMES: Record<keyof PermittedFacts, string> = {
  TransactionAmt: "Amount", ProductCD: "What was bought", card1: "Card", card2: "Card detail 2",
  card3: "Card detail 3", card4: "Card network", card5: "Card detail 5", card6: "Card type",
  addr1: "Billing region", addr2: "Billing country", P_emaildomain: "Payer email provider",
  R_emaildomain: "Receiver email provider",
};
