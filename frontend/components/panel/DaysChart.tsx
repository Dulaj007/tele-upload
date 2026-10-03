"use client";

import { useState, type CSSProperties, type KeyboardEvent } from "react";
import { money, number } from "@/lib/format";
import { Choice } from "./parts";

export type Day = { day: string; downloads: number; amount_usd: string };
type Measure = "money" | "downloads";

/** The next round number: 1, 2 or 5 with zeros. */
function roundUp(value: number): number {
  if (value <= 0) return 1;
  const power = 10 ** Math.floor(Math.log10(value));
  return [1, 2, 5, 10].map((n) => n * power).find((n) => n >= value)!;
}

const short = (day: string) => new Date(`${day}T12:00:00`).toLocaleDateString("en", { day: "numeric", month: "short" });

/** Thirty days as bars. One measure at a time, because dollars and downloads share no scale. */
export default function DaysChart({ days }: { days: Day[] }) {
  const [measure, setMeasure] = useState<Measure>("money");
  const [active, setActive] = useState<number | null>(null);

  const value = (day: Day) => (measure === "money" ? Number(day.amount_usd) : day.downloads);
  const label = (amount: number) => (measure === "money" ? money(amount) : number(amount));
  const highest = Math.max(...days.map(value));
  const top = measure === "money" ? roundUp(highest) : Math.max(4, roundUp(highest));
  const sum = days.reduce((total, day) => total + value(day), 0);
  const shown = active === null ? null : days[active]!;

  function move(event: KeyboardEvent) {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!step) return;
    event.preventDefault();
    setActive((now) => Math.min(days.length - 1, Math.max(0, (now ?? days.length) + step)));
  }

  return (
    <figure className="chart">
      <figcaption>
        <div>
          <h2>Last 30 days</h2>
          <p className="soft num" aria-live="polite">
            {shown ? (
              <>
                <b>{short(shown.day)}</b>: {money(shown.amount_usd)} with {number(shown.downloads)} {shown.downloads === 1 ? "download" : "downloads"}
              </>
            ) : (
              <>{label(sum)} together</>
            )}
          </p>
        </div>
        <Choice label="Show" value={measure} options={{ money: "Earnings", downloads: "Downloads" }} onChange={setMeasure} />
      </figcaption>
      <div className="plot" tabIndex={0} role="img" aria-label={`${measure === "money" ? "Earnings" : "Downloads"} per day, ${label(sum)} in 30 days. The arrow keys go through the days.`} onKeyDown={move} onPointerLeave={() => setActive(null)} onBlur={() => setActive(null)}>
        {[1, 0.5, 0].map((part) => (
          <span key={part} className="rule num" style={{ "--at": part } as CSSProperties}>
            {part > 0 && label(top * part)}
          </span>
        ))}
        <div className="bars">
          {days.map((day, i) => (
            <i key={day.day} data-active={i === active} onPointerEnter={() => setActive(i)} style={{ "--part": value(day) / top } as CSSProperties} />
          ))}
        </div>
      </div>
      <div className="axis soft num" aria-hidden="true">
        {[0, 10, 20, days.length - 1].map((i) => days[i] && <span key={i}>{short(days[i].day)}</span>)}
      </div>
      <details>
        <summary>As a table</summary>
        <table className="table compact">
          <thead>
            <tr>
              <th>Day</th>
              <th className="right">Downloads</th>
              <th className="right">Earnings</th>
            </tr>
          </thead>
          <tbody>
            {days.toReversed().map((day) => (
              <tr key={day.day}>
                <td>{short(day.day)}</td>
                <td className="right num">{number(day.downloads)}</td>
                <td className="right num">{money(day.amount_usd)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
