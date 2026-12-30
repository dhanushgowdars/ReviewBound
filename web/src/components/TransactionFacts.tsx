import { savedFacts, type CaseWords } from "../caseWords";
import { Check, CreditCard, EnvelopeSimple, MapPin, Minus, Receipt, Warning, type Icon } from "../shell/icons";
import type { CaseItem, Investigation, InvestigationFact, PermittedFacts } from "../types";

const GROUPS: [name: string, icon: Icon, fields: (keyof PermittedFacts)[]][] = [
  ["Payment", Receipt, ["TransactionAmt", "ProductCD"]],
  ["Card", CreditCard, ["card1", "card6", "card4", "card2", "card3", "card5"]],
  ["Billing", MapPin, ["addr1", "addr2"]],
  ["Email", EnvelopeSimple, ["P_emaildomain", "R_emaildomain"]],
];
/** Which facts a part of the score was worked out from, so pointing at one marks the other. */
const LINKS: Record<string, string[]> = {
  amount_vs_usual: ["TransactionAmt"], amount_size: ["TransactionAmt"], card_history: ["card1"], recent_payments: ["card1"],
  region: ["addr1"], email_match: ["P_emaildomain", "R_emaildomain"], card1_prior_count: ["card1"], card1_prior_mean_amount: ["card1"],
  proxy_prior_count: ["card1", "addr1", "P_emaildomain"], proxy_prior_mean_amount: ["card1", "addr1", "P_emaildomain"],
};

/** Every permitted fact: recorded, missing for this payment, or never kept by this source. */
export default function TransactionFacts({ item, investigation, words, hot }: {
  item: CaseItem; investigation: Investigation | null; words: CaseWords; hot: string | null;
}) {
  const facts = investigation?.facts ?? savedFacts(item), linked = hot ? LINKS[hot] ?? [hot] : [];
  const number = (status: InvestigationFact["status"]) => facts.filter((fact) => fact.status === status).length;
  const missing = number("missing"), never = number("not_recorded");
  const order = { present: 0, missing: 1, not_recorded: 2 };
  return <section id="facts" aria-labelledby="facts-title">
    <div className="head"><h2 id="facts-title" tabIndex={-1}>Transaction facts</h2><p>What was known when the payment was scored</p></div>
    <dl className="legend">
      <div data-s="present"><dt><Check size={14} weight="bold" aria-hidden="true" />{number("present")} recorded</dt><dd>A saved value.</dd></div>
      <div data-s={missing ? "missing" : "not_recorded"}><dt>{missing ? <Warning size={14} weight="fill" aria-hidden="true" /> : <Check size={14} weight="bold" aria-hidden="true" />}{missing} missing</dt><dd>Kept by this source, but empty for this payment.</dd></div>
      <div data-s="not_recorded"><dt><Minus size={14} weight="bold" aria-hidden="true" />{never} never recorded</dt><dd>Not kept by this source for any payment. It says nothing about this one.</dd></div>
    </dl>
    <div className="facts">{GROUPS.map(([name, Glyph, fields]) => {
      const rows = fields.map((field) => facts.find((fact) => fact.field === field)).filter((fact) => fact !== undefined).sort((a, b) => order[a.status] - order[b.status]);
      return <div key={name}><h3><Glyph size={17} aria-hidden="true" />{name}</h3><dl>
        {rows.map((fact) => <div key={fact.field} data-field={fact.field} data-s={fact.status} data-on={linked.includes(fact.field) || undefined}>
          <dt>{words.factName(fact.field, fact.label)}</dt>
          <dd>{fact.status === "missing" ? <><Warning size={13} weight="fill" aria-hidden="true" />Missing</> : fact.status === "not_recorded" ? "Never recorded" : words.factValue(fact.field, fact.value)}</dd>
        </div>)}</dl></div>;
    })}</div>
  </section>;
}
