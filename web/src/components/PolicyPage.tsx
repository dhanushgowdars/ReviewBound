import { useState } from "react";
import { CaretDown } from "../shell/icons";
import { SectionNav } from "../shell/SectionNav";
import { PageTop } from "../shell/Shell";
import PolicyCapacity from "./PolicyCapacity";
import PolicyRelease from "./PolicyRelease";
import ReviewWorth from "./ReviewWorth";

const SECTIONS = [{ id: "capacity", label: "Four capacities" }, { id: "worth", label: "Review economics" }, { id: "release", label: "Full release" }];

/** Measured trade-offs first, then the reader's own arithmetic. The two never share a table. */
export default function PolicyPage() {
  const [opened, setOpened] = useState(false);
  return <div className="report policy">
    <PageTop title="More reviews find more fraud, and more of them find nothing"
      lead="Compare four review capacities on historical payments. Then work out, with your own numbers, when a review is worth its cost." />
    <SectionNav sections={SECTIONS} name="Policy Lab sections" />
    <PolicyCapacity />
    <ReviewWorth />
    <section id="release" aria-labelledby="release-title">
      <details className="full" onToggle={(event) => { if (event.currentTarget.open) setOpened(true); }}>
        <summary><h2 id="release-title" tabIndex={-1}>Full release</h2><span>For the owner’s private set-up: amount coverage, differences, the older cost scenario and every hash</span><CaretDown size={16} weight="bold" aria-hidden="true" /></summary>
        {opened && <PolicyRelease />}
      </details>
    </section>
  </div>;
}
