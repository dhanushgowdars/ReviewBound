import type { ReactNode } from "react";
import { ago, behaviourValue, isFirstTime, type CaseWords, type FactValue } from "../caseWords";
import type { CaseItem, Investigation } from "../types";
import { CardTrail } from "../visuals/CardTrail";
import { clock, count } from "../visuals/format";
import { drawn } from "./ContributionList";
import type { Hot } from "./Reasons";

const Missing = () => <em className="gone">Missing</em>;
const amount = (value: FactValue) => (value === null ? null : Number(value));
const times = (value: number) => value.toLocaleString("en-US", { maximumFractionDigits: value < 0.1 ? 2 : 1 });

/** How this payment compares with the earlier ones on the same card value. Saved inputs and saved payments only. */
export default function Behaviour({ item, investigation, words, hot, onHot }: {
  item: CaseItem; investigation: Investigation; words: CaseWords;
} & Hot) {
  const { behaviour, card_history: history } = investigation, demo = words.kind === "demo";
  const get = (key: string) => behaviourValue(behaviour, key), now = item.permitted_facts.TransactionAmt;
  const rows = [...history.items].sort((a, b) => b.transaction_dt - a.transaction_dt), otherDay = rows.some((row) => row.relative_day !== item.relative_day);
  const largest = Math.max(0, ...rows.map((row) => row.amount ?? 0));
  const ratio = amount(get(demo ? "amount_vs_usual" : "amount_vs_card1_average"));
  const linked = (group: string) => ({ "data-on": hot === group || undefined, onPointerEnter: () => onHot(group), onPointerLeave: () => onHot(null) });
  const counted = (value: FactValue) => (value === null ? <Missing /> : typeof value === "number" ? count(value) : value);
  const cell = (value: string | null) => value ?? <Missing />;
  const comparison = (name: string, usual: string): ReactNode => <><h3>{name}</h3>{ratio !== null ? <>
    {/* The server rounds it: a zero means less than its smallest step, not a missing value. */}
    <p><b>{ratio > 0 ? times(ratio) : demo ? "Under 0.1" : "Under 0.01"}×</b></p>
    <span aria-hidden="true"><i style={{ width: `${Math.min(100, 100 / ratio)}%` }} /><small>{usual}</small></span>
    <span aria-hidden="true"><i data-this="" style={{ width: `${Math.min(100, 100 * ratio)}%` }} /><small>This one</small></span></> : <p><Missing /></p>}</>;

  const payment = drawn(item, investigation);
  // The dashed circle needs the same comparison, under the name the drawing knows.
  if (!demo && ratio) payment.parts = [{ group: "amount_vs_usual", display_name: "", contribution: 0, actual_value: ratio, missing: false }];
  const groupAverage = amount(get("card1_prior_mean_amount")), matchAverage = amount(get("proxy_prior_mean_amount"));
  const inLastHour = rows.filter((row) => item.transaction_dt - row.transaction_dt <= 3600).length;
  const hourIsWhole = history.total_earlier <= rows.length || inLastHour < rows.length;

  return <section id="behaviour" aria-labelledby="behaviour-title">
    <div className="head"><h2 id="behaviour-title" tabIndex={-1}>{demo ? "Behaviour on this card" : "Behaviour of this masked card group"}</h2>
      {rows.length > 0 && <p>Circle area is amount.{ratio !== null && ratio > 1 && ` The dashed circle is the ${demo ? "card’s usual" : "group’s average"} amount.`}</p>}</div>
    {!demo && <p className="line">The dataset hides card identities. One group can hold more than one real card, so read this as a pattern, not as one person’s history.</p>}
    {!history.available ? <p className="unavailable"><b>No earlier payments can be shown</b>{demo ? "The card is missing for this payment." : "The masked card group is missing for this payment."}</p>
      : rows.length === 0 ? <p className="unavailable"><b>No earlier payment in this run</b>This is the first one here on {words.card}.</p>
      : <CardTrail payment={payment} amountText={words.amount} />}

    {behaviour.length === 0 ? <p className="line">The comparison values were not saved for this run.</p> : demo ? <div className="versus">
      <div className="ratio" {...linked("amount_vs_usual")}>{comparison("Against the usual amount", "Usual")}</div>
      <div {...linked("recent_payments")}><h3>In the last hour</h3><p><b>{counted(get("recent_payments"))}</b> earlier payments</p></div>
      <div {...linked("card_history")}><h3>Card history</h3><p><b>{counted(get("card_history"))}</b> earlier payments</p></div>
      <div {...linked("region")}><h3>Billing region</h3><p>{get("region") === null ? <b><Missing /></b>
        : <><b>{isFirstTime(get("region")) ? "New" : "Seen"}</b> {isFirstTime(get("region")) ? "to this card" : "on this card before"}</>}</p></div>
    </div> : <div className="versus">
      <div className="ratio" {...linked("card1_prior_mean_amount")}>{comparison("Against the group’s average", "Average")}</div>
      <div {...linked("card1_prior_count")}><h3>Same card group</h3><p><b>{counted(get("card1_prior_count"))}</b> earlier payments{groupAverage !== null && <small>{words.amount(groupAverage)} on average</small>}</p></div>
      <div {...linked("proxy_prior_count")}><h3>Same group, address and email</h3><p><b>{counted(get("proxy_prior_count"))}</b> earlier payments{matchAverage !== null && <small>{words.amount(matchAverage)} on average</small>}</p></div>
      <div><h3>In the last hour</h3><p>{history.available ? <><b>{hourIsWhole ? count(inLastHour) : `${rows.length} or more`}</b> in this run</> : <b><Missing /></b>}</p></div>
    </div>}

    {rows.length > 0 && <div className="scroll" tabIndex={0} role="region" aria-label="Earlier payments. Scrolls sideways when narrow">
      <table className="past-table">
        <caption>{history.total_earlier > rows.length ? `The latest ${rows.length} of ${count(history.total_earlier)} earlier payments in this run` : `Earlier payments on ${words.card}${otherDay ? " in this run" : " today"}`}</caption>
        <thead><tr><th scope="col">Time</th><th scope="col">Before this one</th><th scope="col" className="n">Amount</th><th scope="col">Product</th><th scope="col">{demo ? "Billing region" : "Address field 1"}</th><th scope="col">Payer email</th></tr></thead>
        <tbody>{rows.map((row) => <tr key={row.transaction_id}>
          <td>{otherDay ? `Day ${row.relative_day}, ` : ""}{clock(row.transaction_dt)}</td><td>{ago(item.transaction_dt - row.transaction_dt)}</td>
          <td className="n"><b>{row.amount === null ? <Missing /> : words.amount(row.amount)}</b></td><td>{cell(row.product)}</td>
          <td>{row.region === null ? <Missing /> : words.factValue("addr1", row.region)}</td><td>{cell(row.payer_email)}</td></tr>)}</tbody>
      </table></div>}
    {history.available && <p className="line">{largest > 0 && now !== null && now > largest && `This payment is ${times(now / largest)} times the largest earlier one shown. `}{history.scope.replace("card1 value", demo ? "card" : "masked card group").replace("this replay's", "this run's")}</p>}
  </section>;
}
