const inr = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });

export const rupees = (value: number | null) => (value === null ? "Missing" : `₹${inr.format(value)}`);
export const count = (value: number) => value.toLocaleString("en-US");
export const signed = (value: number) => (value > 0 ? `+${value}` : value < 0 ? `−${Math.abs(value)}` : "0");
/** Hours and minutes of a time in seconds. The data has no date and no time zone. */
export const clock = (seconds: number) => {
  const day = seconds % 86400, two = (value: number) => String(Math.floor(value)).padStart(2, "0");
  return `${two(day / 3600)}:${two((day % 3600) / 60)}`;
};
const NUMBERS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"];
export const inWords = (value: number) => NUMBERS[value] ?? count(value);
export const capital = (text: string) => text.replace(/^\w/, (letter) => letter.toUpperCase());
