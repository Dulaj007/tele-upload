"use client";

import { useEffect, useState, type ReactNode } from "react";
import Lock from "@/components/Lock";
import Qr from "@/components/Qr";
import { Notice } from "@/components/ui";
import { api, messageOf } from "@/lib/api";
import { bytes, extension } from "@/lib/format";
import { useAction, useSecondsLeft } from "@/lib/hooks";
import type { SharedFile } from "@/lib/server";

type Step = { step: number; total_steps: number; wait_seconds: number; token: string };
type Handoff = { deep_link: string; expires_in: number };
/** A step and the moment its wait is over */
type Turn = Step & { until: number };

const turn = (step: Step): Turn => ({ ...step, until: performance.now() + step.wait_seconds * 1000 });

/**
 * The way to a file. The wait is checked by the server: every step gives a signed token that
 * is good for one use, and not before its time. The countdown here only shows it.
 */
export default function Gate({ file, steps, keptMinutes, children }: { file: SharedFile; steps: number; keptMinutes: number; children: ReactNode }) {
  const [current, setCurrent] = useState<Turn | null>(null);
  const [handoff, setHandoff] = useState<(Handoff & { until: number }) | null>(null);
  const [round, setRound] = useState(0);
  const [failed, setFailed] = useState<string | null>(null);
  const { busy, error, run, setError } = useAction();
  const path = `/d/${file.slug}`;

  useEffect(() => {
    const stop = new AbortController();
    api<Step>(path, { signal: stop.signal }).then(
      (step) => setCurrent(turn(step)),
      (problem) => stop.signal.aborted || setFailed(messageOf(problem)),
    );
    return () => stop.abort();
  }, [path, round]);

  function restart() {
    setCurrent(null);
    setHandoff(null);
    setFailed(null);
    setError(null);
    setRound(round + 1);
  }

  const goOn = () =>
    run(async () => {
      const { step, token, total_steps } = current!;
      if (step < total_steps) {
        setCurrent(turn(await api<Step>(`${path}/advance`, { body: { token, step } })));
      } else {
        const link = await api<Handoff>(`${path}/unlock`, { body: { token } });
        setHandoff({ ...link, until: performance.now() + link.expires_in * 1000 });
      }
    });

  const total = current?.total_steps ?? steps;
  const step = current?.step ?? 1;

  return (
    <div className="gate">
      <LockView total={total} current={current} arrived={handoff !== null} cargo={extension(file.name)} trip={round} />
      <div className="gate-card">
        <div>
          <h1>{file.name}</h1>
          <p className="soft">
            {bytes(file.size_bytes)}, shared by {file.owner}
          </p>
        </div>

        {failed ? (
          <Notice kind="bad">
            {failed}{" "}
            <button type="button" className="link" onClick={restart}>
              Try again
            </button>
          </Notice>
        ) : handoff ? (
          <Handover key={handoff.deep_link} handoff={handoff} keptMinutes={keptMinutes} restart={restart} />
        ) : (
          <Wait key={current?.token ?? "first"} current={current} step={step} total={total} busy={busy} goOn={goOn} />
        )}
        {error && (
          <Notice kind="bad">
            {error}{" "}
            <button type="button" className="link" onClick={restart}>
              Start again
            </button>
          </Notice>
        )}
        {children}
      </div>
    </div>
  );
}

function LockView({ total, current, arrived, cargo, trip }: { total: number; current: Turn | null; arrived: boolean; cargo: string; trip: number }) {
  const left = useSecondsLeft(current?.until ?? 0, 1);
  const ready = current !== null && left === 0;
  return (
    <Lock
      steps={total}
      at={arrived ? total + 1 : (current?.step ?? 1)}
      filling={current !== null}
      seconds={current?.wait_seconds}
      ready={ready}
      cargo={cargo}
      trip={trip}
      still={current === null}
    />
  );
}

function Wait({ current, step, total, busy, goOn }: { current: Turn | null; step: number; total: number; busy: boolean; goOn: () => void }) {
  const wait = current?.wait_seconds ?? 10;
  const left = useSecondsLeft(current?.until ?? Infinity, wait);
  const ready = current !== null && left === 0;
  const last = step === total;
  return (
    <div className="gate-row">
      <div>
        <h2 className="sr">
          Step {step} of {total}
        </h2>
        <p>
          <b>
            Lock {step} of {total}
          </b>
        </p>
        <p className="soft">
          {ready ? (last ? "The last gate is open." : "The gate is open.") : last ? "One more, then the file is yours." : "The water is rising."}
        </p>
      </div>
      {ready ? (
        <button type="button" className="beam" onClick={goOn} disabled={busy}>
          {last ? "Get the file" : "Go on"}
        </button>
      ) : (
        <span className="count" role="timer" aria-label={`${left} seconds left`}>
          {left}
        </span>
      )}
    </div>
  );
}

function Handover({ handoff, keptMinutes, restart }: { handoff: Handoff & { until: number }; keptMinutes: number; restart: () => void }) {
  const left = useSecondsLeft(handoff.until, handoff.expires_in);
  if (left === 0) {
    return (
      <Notice>
        This link to the bot has expired.{" "}
        <button type="button" className="link" onClick={restart}>
          Start again
        </button>
      </Notice>
    );
  }
  return (
    <div className="handoff">
      <div className="form">
        <p>
          Telegram has your file. Open the bot and press <b>Start</b>.
        </p>
        <div>
          <a className="beam" href={handoff.deep_link}>
            Open Telegram
          </a>
        </div>
        <p className="soft">
          Works once, for another {left > 90 ? `${Math.ceil(left / 60)} minutes` : `${left} seconds`}. Save the file when it arrives, the bot
          takes it back after {keptMinutes} minutes.
        </p>
      </div>
      <Qr text={handoff.deep_link} label="The same link as a QR code, for Telegram on your phone" />
    </div>
  );
}
