import { useId, type CSSProperties } from "react";

type Props = {
  /** Number of chambers: one for every step of the gate. */
  steps: number;
  /** Where the boat is: 1 is the first chamber, steps + 1 the upper canal. 0 and steps + 2 are out of sight. */
  at: number;
  /** The water in the boat's chamber is on its way up, or there already. */
  filling?: boolean;
  /** How long that takes, in seconds. */
  seconds?: number;
  /** The gate ahead of the boat has a green lamp. */
  ready?: boolean;
  /** What is written on the crate. */
  cargo?: string;
  /** A new number brings a new boat, without the old one sailing back. */
  trip?: number;
  /** Everything is in its place already. Without this, the boat could sail there while the page loads. */
  still?: boolean;
};

/* Sizes in the units of the drawing. Everything beyond its edges is drawn 1000 units
   further, so the canal runs through on wide screens. */
const BOTTOM = 300; // water of the lower canal
const TOP = 150; // water of the upper canal
const DEPTH = 46;
const LOWER = 170; // length of the lower canal
const UPPER = 190;
const HEIGHT = 380;
const FAR = 1000;

/** Values that the style sheet works with */
const vars = (values: Record<`--${string}`, string | number>) => values as CSSProperties;

/**
 * A staircase of locks. The boat with the file goes up one chamber per step: the water rises
 * while the visitor waits, and the gate opens when they go on. All movement is CSS.
 */
export default function Lock({ steps, at, filling = false, seconds = 10, ready = false, cargo = "FILE", trip = 0, still = false }: Props) {
  const id = useId();
  const chamber = steps < 3 ? 720 / steps : 240;
  const width = LOWER + chamber * steps + UPPER;
  const rise = (BOTTOM - TOP) / steps;

  /** Water level after so many chambers */
  const level = (chambers: number) => BOTTOM - rise * chambers;
  const wall = (gate: number) => LOWER + chamber * gate;

  const boatX = at < 1 ? -FAR * 0.8 : at > steps + 1 ? width + FAR * 0.8 : wall(at - 1) + (at > steps ? UPPER : chamber) / 2;
  const boatLevel = level(at > steps ? steps : at < 1 ? 0 : filling ? at : at - 1);
  const seen = 490; // what a phone shows of the width
  const pan = Math.min(1, Math.max(0, (boatX - seen / 2) / (width - seen)));

  // The water waits until the boat is in and the gate behind it is shut
  const sailing = at > 1 && seconds > 4 ? 2 : 0;
  const time = filling ? { "--time": `${seconds - sailing}s`, "--delay": `${sailing}s` } : { "--time": "0s", "--delay": "0s" };

  const chambers = Array.from({ length: steps }, (_, i) => i + 1);
  const gates = Array.from({ length: steps + 1 }, (_, i) => i);

  return (
    <div className="lock" data-still={still} style={vars({ "--pan": pan })} aria-hidden="true">
      <svg viewBox={`0 -22 ${width} ${HEIGHT + 22}`} overflow="visible">
        <defs>
          <pattern id={`${id}brick`} width="28" height="14" patternUnits="userSpaceOnUse">
            <rect width="28" height="14" fill="var(--brick)" />
            <path d="M0 .5h28M0 7.5h28M7 0v7M21 7v7" stroke="var(--brick-line)" />
          </pattern>
          <pattern id={`${id}pole`} width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(-35)">
            <rect width="14" height="14" fill="#fff" />
            <rect width="14" height="7" fill="#141b1a" />
          </pattern>
          {chambers.map((n) => (
            <clipPath key={n} id={`${id}c${n}`}>
              <rect x={wall(n - 1)} y="0" width={chamber} height={level(n - 1) + DEPTH} />
            </clipPath>
          ))}
        </defs>

        <Trees width={width} />

        {/* Banks, from the far end of the upper canal down to the lower one */}
        <path
          fill="var(--earth)"
          d={`M${-FAR} ${BOTTOM - 14}H${wall(0)}${chambers.map((n) => `L${wall(n - 1)} ${level(n) - 20}H${wall(n)}`).join("")}H${width + FAR}V${HEIGHT + 60}H${-FAR}Z`}
        />
        <House x={width + 170} y={TOP - 20} />
        <Sign x={width - 74} y={TOP - 20} />

        {/* Masonry behind the water, and what everything stands on */}
        {chambers.map((n) => (
          <g key={n}>
            <rect x={wall(n - 1)} y={level(n) - 20} width={chamber} height={HEIGHT + 60 - level(n) + 20} fill={`url(#${id}brick)`} />
            <rect x={wall(n - 1)} y={level(n) - 22} width={chamber} height="9" fill="var(--stone)" />
            <rect x={wall(n - 1)} y={level(n) - 13} width={chamber} height="6" fill="#000" opacity="0.18" />
          </g>
        ))}
        <rect x={-FAR} y={BOTTOM + DEPTH} width={FAR + LOWER} height="90" fill="var(--brick-line)" />
        <rect x={wall(steps)} y={TOP - 14} width={UPPER + FAR} height={HEIGHT + 74 - TOP} fill={`url(#${id}brick)`} />
        <rect x={wall(steps)} y={TOP - 22} width={UPPER + FAR} height="9" fill="var(--stone)" />

        {/* The boat, with the water in front of it */}
        <g key={trip} className="lock-boat" style={vars({ "--x": boatX })}>
          <g className="lock-lift" style={vars({ "--y": boatLevel, ...time })}>
            <Boat cargo={cargo} />
          </g>
        </g>

        <Water x={-FAR} width={FAR + LOWER} y={BOTTOM} height={DEPTH} />
        {chambers.map((n) => {
          const fill = at > n || (at === n && filling) ? 1 : 0;
          const drain = at < n ? { "--time": "2s", "--delay": "0s" } : {};
          return (
            <g key={n} clipPath={`url(#${id}c${n})`}>
              <g className="lock-water" style={vars({ "--fill": fill, "--rise": rise, ...time, ...drain })}>
                <Water x={wall(n - 1)} width={chamber} y={level(n)} height={rise + DEPTH} />
              </g>
            </g>
          );
        })}
        <Water x={wall(steps)} width={UPPER + FAR} y={TOP} height={DEPTH} />

        {gates.map((n) => {
          const y = level(n); // the water on both sides while a boat goes through
          const height = 138;
          return (
            <g key={n} transform={`translate(${wall(n)} 0)`}>
              {/* The sill that the gate stands on */}
              <path d={`M-13 ${y + DEPTH}h26v${HEIGHT - y}h-26z`} fill="var(--stone)" />
              <path className="lock-frame" d={`M-15 ${y + DEPTH}V${y - height}H15V${y + DEPTH}`} fill="none" stroke="var(--stone)" strokeWidth="5" opacity="0.55" />
              <g className="lock-gate" data-pass={at > n && (n > 0 || trip > 0)} style={vars({ "--lift": `${-DEPTH - 72}px` })}>
                <rect x="-8" y={y - 16} width="16" height={DEPTH + 16} fill="#141b1a" />
                <path d={`M-8 ${y - 2}h16M-8 ${y + 14}h16M-8 ${y + 30}h16`} stroke="#fff" strokeWidth="3" opacity="0.85" />
              </g>
              <path d={`M-19 ${y + DEPTH}V${y - height}h7V${y + DEPTH}zM12 ${y + DEPTH}V${y - height}h7V${y + DEPTH}z`} fill={`url(#${id}pole)`} />
              <rect x="-24" y={y - height - 7} width="48" height="9" rx="1" fill="var(--iron)" />
              <rect x="-33" y={y - height + 20} width="14" height="26" rx="3" fill="var(--iron)" />
              <circle className="lock-lamp" data-go={at === n && (ready || n === 0)} cx="-26" cy={y - height + 33} r="4.6" />
            </g>
          );
        })}
      </svg>
    </div>
  );
}

function Water({ x, width, y, height }: { x: number; width: number; y: number; height: number }) {
  // One wave is 60 long and moves by exactly that, so the end of the movement looks like its start
  const start = Math.floor(x / 60) * 60;
  const waves = Math.ceil((x + width - start) / 60) + 1;
  const crest = (dy: number) => `M${start} ${y + dy}${"q15 -4 30 0t30 0".repeat(waves)}`;
  return (
    <svg x={x} y={y - 8} width={width} height={height + 8} viewBox={`${x} ${y - 8} ${width} ${height + 8}`}>
      <rect x={x} y={y + 8} width={width} height={height} fill="var(--water-deep)" opacity="0.93" />
      <g className="lock-wave">
        <path d={`${crest(0)}V${y + 26}H${start}Z`} fill="var(--water)" />
        <path d={crest(0)} fill="none" stroke="#fff" strokeWidth="1.6" opacity="0.55" />
        <path d={crest(13)} fill="none" stroke="#fff" strokeWidth="1.2" opacity="0.16" />
      </g>
    </svg>
  );
}

/** A barge, 124 long. Zero is the water line. */
function Boat({ cargo }: { cargo: string }) {
  return (
    <g className="lock-bob">
      <path d="M-62 -16H50Q62 -16 66 -22L58 6Q56 12 48 12H-52Q-60 12 -61 5Z" fill="#141b1a" />
      <path d="M-61.6 -11H57L55 -5H-61.2Z" fill="#ff6a3a" />
      <rect x="-56" y="-38" width="32" height="22" fill="#fff" />
      <rect x="-60" y="-42" width="40" height="5" rx="1" fill="#141b1a" />
      <path d="M-51 -33h9v9h-9zM-38 -33h9v9h-9z" className="lock-window" />
      <path d="M-46 -42v-17" stroke="#141b1a" strokeWidth="2" />
      <path d="M-46 -59h15l-4 4.5 4 4.5h-15z" fill="#ff6a3a" />
      <rect x="-13" y="-46" width="58" height="30" fill="#f0c65a" />
      <path d="M-13 -46h58v30h-58zM-6 -46v30M38 -46v30" fill="none" stroke="#a97d1c" strokeWidth="2" />
      <text x="16" y="-25.5" textAnchor="middle" fontSize={cargo.length > 4 ? 14 : 17} className="lock-cargo">
        {cargo}
      </text>
    </g>
  );
}

function House({ x, y }: { x: number; y: number }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <path d="M0 0v-46l44-30 44 30V0z" fill="var(--brick)" />
      <path d="M-9 -43l53 -37 53 37" fill="none" stroke="var(--iron)" strokeWidth="8" />
      <path d="M14 -40h20v22h-20zM54 -40h20v22h-20z" className="lock-window" stroke="#fff" strokeWidth="3" />
      <path d="M36 0v-14h16V0z" fill="#141b1a" />
    </g>
  );
}

function Sign({ x, y }: { x: number; y: number }) {
  return (
    <g transform={`translate(${x} ${y})`}>
      <path d="M0 0v-62" stroke="var(--iron)" strokeWidth="5" />
      <path d="M-46 -84H42l14 13 -14 13H-46z" fill="#fff" stroke="#141b1a" strokeWidth="2.5" />
      <text x="2" y="-65.5" textAnchor="middle" fontSize="17" className="lock-cargo">
        Telegram
      </text>
    </g>
  );
}

/** Poplars on the horizon. Fixed places, so server and browser draw the same. */
function Trees({ width }: { width: number }) {
  const trees = [-860, -790, -735, -560, -505, -330, -270, -215, 40, 96, 330, 384, 610, 660, 712, 905, 1130, 1330, 1390, 1560, 1620, 1690, 1850];
  return (
    <g fill="var(--tree)">
      {trees.map((x, i) => {
        const tall = 96 + ((i * 37) % 44);
        const ground = BOTTOM - Math.min(1, Math.max(0, x / width)) * (BOTTOM - TOP) + 20;
        return (
          <g key={x}>
            <ellipse cx={x} cy={ground - tall * 0.62} rx={13 + (i % 3) * 2} ry={tall * 0.56} />
            <rect x={x - 2} y={ground - 40} width="4" height="60" />
          </g>
        );
      })}
    </g>
  );
}
