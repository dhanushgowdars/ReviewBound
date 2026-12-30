import { describe, expect, it } from "vitest";
import { DATASET, INPUTS, PERIODS, RECORDS, SEARCH, SIMPLE_MODELS, VARIANTS, type RecordName } from "./methodology";
import page from "./components/Methodology.tsx?raw";

// The page may only repeat what a committed record says. These tests read the records themselves.
const files = import.meta.glob<string>(["../../docs/*.md", "../../docs/research/**/*.md", "../../docs/results/**/*.md"], { query: "?raw", import: "default", eager: true });
const plain = (text: string) => text.replace(/\*\*|`/g, "").replace(/\s+/g, " ");
const record = (name: RecordName) => { const text = files[`../../${RECORDS[name]}`]; if (!text) throw new Error(`${RECORDS[name]} is missing`); return plain(text); };
const comma = (value: number) => value.toLocaleString("en-US");

describe("the methodology facts", () => {
  it("names only records that exist", () => { for (const name of Object.keys(RECORDS) as RecordName[]) expect(record(name).length).toBeGreaterThan(500); });

  it("has the dataset and the periods of the inventory and the contract", () => {
    expect(record("data")).toContain(`| data/raw/train_transaction.csv | 3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642 | ${comma(DATASET.payments)} | ${DATASET.columns} |`);
    expect(record("data")).toContain(`isFraud = 1 | ${comma(DATASET.fraud)} (3.499%)`);
    const [train, dev, held] = PERIODS;
    expect(record("contract")).toContain(`| ${comma(train.rows)} | 60% |`);
    expect(record("contract")).toContain(`Days ${dev.first}–${dev.last}; 8,812,800 <= TransactionDT < 12,182,400 | ${comma(dev.rows)} |`);
    expect(record("contract")).toContain(`Days ${held.first}–${held.last}; 12,268,800 <= TransactionDT < 15,724,800 | ${comma(held.rows)} |`);
  });

  it("counts the inputs of the locked protocol", () => {
    const text = record("locked"), sizes = [5, 10, 10, 5, 4, 3, 1];
    expect(INPUTS.map((row) => row.n3)).toEqual(sizes);
    for (const [index, name] of ["Released numbers", "Released categories", "Velocity", "Amount", "Change", "Sharing", "Time"].entries()) expect(text).toContain(`| ${name}, ${sizes[index]} |`);
    expect(INPUTS.reduce((sum, row) => sum + row.n3, 0)).toBe(38);
    expect(INPUTS.reduce((sum, row) => sum + row.a0, 0)).toBe(16);
    expect(record("comparison")).toContain("LightGBM with 16 inputs and one-hot categories");
  });

  it("has every simple model, setting and setup as recorded", () => {
    for (const row of SIMPLE_MODELS) expect(record("comparison")).toContain(`| ${row.name} | ${row.found} | ${row.wrong} |`);
    for (const row of SEARCH) expect(record("second")).toContain(`| ${row.slice(0, 5).join(" | ")} | ${row[5].toFixed(9).slice(1)} |`);
    for (const row of VARIANTS) expect(record("comparison")).toMatch(new RegExp(`\\| ${row.name} \\| \\d+ \\| [\\d,]+ \\| ${row.full} \\| [\\d,]+ \\| ${row.late} \\| ${row.first} \\|`));
  });

  it("says in the text only what the records say", () => {
    const said: [string, RecordName, string][] = [
      ["12,967 columns in all, 10 of them numbers", "encoding", "10 number columns and 12,957 categories"], ["165,600 values", "journey", "gave the same answer for 165,600 values. Seventeen planted bugs were all caught."],
      ["first 283,459 training payments", "second", "fit only the 283,459-row prefix; the 70,865-row tail"], ["last 70,865", "second", "70,865-row tail"], ["about 18% to 26%", "second", "by about 18%-26%"],
      ["375 training runs", "evidence", "| Total, M3a to M4B | 377 |"], ["Two more trained N3", "evidence", "| M4B | 2 | 2 saved models, identical |"], ["30% to 47%", "journey", "Every model lost 30% to 47% of its finds."], ["713.2", "comparison", "| P1, reference only | 37 | 1,025 | 1,020.8 | 710 | 713.2 |"],
      ["40 of 588", "journey", "40 of 588 on average"], ["2,000 times", "final", "2,000 day draws"], ["3.39% instead of 3.93%", "final", "The fraud rate fell from 3.93% to 3.39%."], ["7 of the 16 points", "final", "about 7 of the 16 points lost"],
      ["No experiment tested it", "final", "No experiment tested it"], ["trained twice", "journey", "N3 was trained twice. Both files were identical."], ["days 41 to 100", "comparison", "Days 41 to 100, inside the training period"],
      ["never trained on this data", "catboost", "CatBoost was not given any project data"], ["all six rules", "comparison", "among setups that pass all six promotion rules"]];
    for (const [words, name, source] of said) { expect(plain(page), words).toContain(words); expect(record(name), source).toContain(source); }
  });
});
