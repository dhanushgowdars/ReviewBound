// How the models were built. These are fixed facts of finished work, so the page holds them and no API
// route is needed. methodology.test.ts looks up every figure in the committed record named beside it.
// Results that the API gives (the held-out test, A0, N3 and the amount rule) are never repeated here.

export const RECORDS = {
  data: "docs/DATA_INVENTORY.md", contract: "docs/EVALUATION_CONTRACT.md", inputs: "docs/FEATURE_CONTRACT.md",
  first: "docs/PHASE_1_RESULTS.md", second: "docs/PHASE_2_RESULTS.md", selection: "docs/PHASE_2_SELECTION.md",
  journey: "docs/AI_RESEARCH_JOURNEY.md", comparison: "docs/MODEL_COMPARISON.md", evidence: "docs/research/evidence/README.md",
  locked: "docs/research/m4-model-selection/M4B_PROTOCOL.md", check: "docs/research/m4-model-selection/M4B_REPORT.md",
  encoding: "docs/research/m3a-encoding-and-iterations/M3A_REPORT.md",
  catboost: "docs/research/m3c2-catboost/SAFETY_REPORT.md", final: "docs/results/final-test/S5_REPORT.md",
} as const;
export type RecordName = keyof typeof RECORDS;

export const DATASET = { payments: 590540, fraud: 20663, columns: 394 };

/** Relative days of the dataset. The split cuts fall inside days 101 and 141, so those days are not scored. */
export const PERIODS = [
  { id: "train", name: "Training", first: 1, last: 101, rows: 354324, use: "The models learn here" },
  { id: "dev", name: "Development", first: 102, last: 140, rows: 115790, use: "Models are compared and chosen here" },
  { id: "held", name: "Held-out", first: 142, last: 181, rows: 112780, use: "Opened once, at the end" },
] as const;
export const LAST_DAY = 182;
export const WINDOWS = { first: 41, last: 100 };

/** The inputs of both models by group. N3 has A0's inputs without the raw card number, and 23 new ones. */
export const INPUTS = [
  { group: "Amount and card history", a0: 5, n3: 5, example: "How many earlier payments this card group made, and their average" },
  { group: "Card, region, email, product", a0: 11, n3: 10, example: "Masked categories. N3 leaves out the raw card number" },
  { group: "Speed", a0: 0, n3: 10, example: "Payments of this card group in the last hour, day and week" },
  { group: "Amount pattern", a0: 0, n3: 5, example: "This amount against the usual one, or the same amount again" },
  { group: "Change", a0: 0, n3: 4, example: "The first time this card group uses this email domain" },
  { group: "Sharing", a0: 0, n3: 3, example: "The same amount charged across many cards in a day" },
  { group: "Time", a0: 0, n3: 1, example: "The hour, counted from the start of the dataset" },
] as const;

/** Labelled frauds found in the same 1,143 reviews on the development days. */
export const SIMPLE_MODELS = [
  { name: "Logistic regression, C = 0.1", kind: "logistic", found: 370, wrong: 773 },
  { name: "Logistic regression, C = 1", kind: "logistic", found: 372, wrong: 771 },
  { name: "Logistic regression, C = 10", kind: "logistic", found: 359, wrong: 784 },
  { name: "Tree, depth 3, leaf 100", kind: "tree", found: 381, wrong: 762 },
  { name: "Tree, depth 3, leaf 500", kind: "tree", found: 384, wrong: 759 },
  { name: "Tree, depth 4, leaf 100", kind: "tree", found: 372, wrong: 771 },
  { name: "Tree, depth 4, leaf 500", kind: "tree", found: 322, wrong: 821 },
] as const;

/** All 16 LightGBM settings, tried inside the training period: leaves, depth, rate, smallest leaf, trees, average precision. */
export const SEARCH: [number, number, string, number, number, number][] = [
  [15, 4, ".03", 100, 693, 0.180544903], [15, 4, ".03", 500, 323, 0.180919778], [15, 4, ".07", 100, 523, 0.181478951],
  [15, 4, ".07", 500, 188, 0.181668308], [15, 8, ".03", 100, 491, 0.181847803], [15, 8, ".03", 500, 194, 0.187384433],
  [15, 8, ".07", 100, 209, 0.18211374], [15, 8, ".07", 500, 133, 0.188855468], [31, 4, ".03", 100, 59, 0.166295965],
  [31, 4, ".03", 500, 356, 0.179475939], [31, 4, ".07", 100, 202, 0.176167015], [31, 4, ".07", 500, 132, 0.17870406],
  [31, 8, ".03", 100, 261, 0.185583835], [31, 8, ".03", 500, 193, 0.180021055], [31, 8, ".07", 100, 626, 0.192580621],
  [31, 8, ".07", 500, 176, 0.180619728],
];

/** Research windows, days 41 to 100: mean frauds found in 1,848 reviews over five seeds. */
export const VARIANTS = [
  { name: "A0", what: "16 inputs, each category as its own columns", full: "992.6", late: "530.8", first: "32.6" },
  { name: "A2", what: "A0 with LightGBM’s own way to read categories", full: "1,110.8", late: "605.6", first: "15.0" },
  { name: "B4", what: "A2 with three sharing inputs", full: "1,113.6", late: "622.2", first: "19.8" },
  { name: "L5", what: "N2 without the time input", full: "1,110.6", late: "651.6", first: "21.2" },
  { name: "N2", what: "A2 with all 23 new inputs", full: "1,120.0", late: "656.2", first: "20.0" },
  { name: "N3", what: "N2 without the raw card number", full: "1,067.2", late: "666.6", first: "40.0" },
] as const;
export const number = (text: string) => Number(text.replace(",", ""));

/** What happened, in order. The held-out result itself comes from the API. */
export const STEPS = [
  { day: "27 November", title: "Limits and A0 fixed", text: "The limits were chosen after seeing the development results, and before any held-out label was opened.", state: "set" },
  { day: "23 December", title: "Better inputs tried", text: "Seven setups were trained with five seeds each, on earlier windows only.", state: "set" },
  { day: "25 December", title: "One locked check", text: "On the development days N3 passed every rule against A0. These days had helped to choose A0.", state: "met" },
  { day: "26 December", title: "One held-out run", text: "On days never used for a choice, N3 failed both limits. The run is closed.", state: "failed" },
] as const;
