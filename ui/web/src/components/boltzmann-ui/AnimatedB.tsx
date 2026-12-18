import { useEffect, useId, useState } from "react";

const PURPLE = "var(--boltz-purple, #4F1985)";

const HEX = "314.7,64.3 564.4,209.2 564.4,497.4 314.7,641.9 64,497.4 64,209.2";

const BX = 319.2;
const BY = 377.1;
const R_MID = 103.3;
const R_W = 66.6;

const STEM_X = 215.6;
const STEM_W = 64.6;

const MOL_HEX = "334.8,368.8 373.6,391.2 373.6,436 334.8,458.4 296,436 296,391.2";
const ATOMS: Array<[number, number]> = [
  [296, 391.2],
  [373.6, 391.2],
  [296, 436],
];

export interface AnimatedBProps {
  size?: number;
  color?: string;
  loop?: boolean;
  glow?: boolean;
  spark?: boolean;
  sheenDelay?: string;
  interactive?: boolean;
}

export default function AnimatedB({
  size = 260,
  color = PURPLE,
  loop = false,
  glow = true,
  spark = true,
  sheenDelay = "4.3s",
  interactive = true,
}: AnimatedBProps) {
  const [run, setRun] = useState(0);
  const [hoverKey, setHoverKey] = useState(0);
  const uid = useId().replace(/:/g, "");
  const clipId = `ab-hex-clip-${uid}`;
  const sheenId = `ab-sheen-grad-${uid}`;
  const depthId = `ab-depth-${uid}`;

  useEffect(() => {
    if (!loop) return;
    const id = setInterval(() => setRun((n) => n + 1), 9000);
    return () => clearInterval(id);
  }, [loop]);

  const css = `
    .ab-wrap { display: inline-block; line-height: 0; }

    .ab-svg {
      overflow: visible;
      display: block;
      max-width: 100%;
      height: auto;
      ${interactive ? "cursor: var(--boltz-cursor-pointer, pointer);" : ""}
      ${glow ? "animation: ab-glow 4.2s ease-in-out 4.8s infinite;" : ""}
    }
    .al-row .ab-svg {
      width: calc(var(--h, 160px) * 0.8717);
      height: auto;
    }
    .ab-box { transform-box: fill-box; transform-origin: center; }
    .ab-enter { animation: ab-enter .9s cubic-bezier(.2,.8,.2,1) both; }

    .ab-outline {
      fill: none; stroke: var(--boltz-purple-stroke, #a47be0); stroke-width: 10; stroke-linejoin: round;
      stroke-dasharray: 1; stroke-dashoffset: 1;
      animation:
        ab-draw 1.2s cubic-bezier(.77,0,.18,1) .1s forwards,
        ab-outline-tone .7s ease 1.7s forwards;
    }

    .ab-liquid {
      transform-box: fill-box; transform-origin: 50% 100%; transform: scaleY(0);
      animation: ab-rise 1.05s cubic-bezier(.65,0,.2,1) .75s forwards;
    }

    .ab-draw {
      fill: none; stroke: var(--boltz-on-purple, #ffffff); stroke-linecap: butt;
      stroke-dasharray: 1 1; stroke-dashoffset: 1; opacity: 0;
    }
    .ab-stem { stroke-width: ${STEM_W}; animation: ab-draw-in .85s cubic-bezier(.7,0,.2,1) 1.65s forwards; }
    .ab-bowl { stroke-width: ${R_W}; animation: ab-draw-in 1.1s cubic-bezier(.7,0,.2,1) 2.15s forwards; }

    .ab-mol {
      stroke-width: 5.5; stroke-linejoin: round; stroke-linecap: round;
      animation: ab-draw-in .9s cubic-bezier(.5,0,.2,1) 3.1s forwards;
    }
    .ab-atom {
      fill: var(--boltz-on-purple, #ffffff); opacity: 0;
      transform-box: fill-box; transform-origin: center; transform: scale(0);
      animation: ab-pop .5s cubic-bezier(.34,1.7,.64,1) forwards;
    }
    .ab-spark {
      fill: none; stroke: var(--boltz-purple-stroke-soft, #d9c4ff); stroke-width: 5.5; stroke-linecap: round; stroke-linejoin: round;
      stroke-dasharray: .07 .93; stroke-dashoffset: 0; opacity: 0;
      animation: ab-fade .6s ease 4.6s forwards, ab-spark-run 3.4s linear 4.6s infinite;
    }

    .ab-sheen {
      opacity: 0;
      animation: ab-sheen 1.2s cubic-bezier(.4,0,.2,1) ${sheenDelay} forwards;
    }
    .ab-wrap.is-interactive:hover .ab-sheen {
      animation: ab-sheen-hover 1s cubic-bezier(.4,0,.2,1);
    }

    @keyframes ab-enter   { from { opacity: 0; transform: scale(.94); } to { opacity: 1; transform: scale(1); } }
    @keyframes ab-draw    { to { stroke-dashoffset: 0; } }
    @keyframes ab-draw-in {
      0%   { stroke-dashoffset: 1; opacity: 0; }
      1%   { stroke-dashoffset: 1; opacity: 1; }
      100% { stroke-dashoffset: 0; opacity: 1; }
    }
    @keyframes ab-outline-tone { to { stroke: ${color}; } }
    @keyframes ab-rise    { to { transform: scaleY(1); } }
    @keyframes ab-pop     { to { opacity: 1; transform: scale(1); } }
    @keyframes ab-fade    { to { opacity: 1; } }
    @keyframes ab-spark-run { to { stroke-dashoffset: -1; } }
    @keyframes ab-glow {
      0%,100% { filter: drop-shadow(0 10px 18px rgba(80,31,132,.14)); }
      50%     { filter: drop-shadow(0 16px 34px rgba(120,60,200,.40)); }
    }
    @keyframes ab-sheen {
      0%   { opacity: 0; transform: translateX(-420px); }
      15%, 85% { opacity: 1; }
      100% { opacity: 0; transform: translateX(820px); }
    }
    @keyframes ab-sheen-hover {
      0%   { opacity: 0; transform: translateX(-420px); }
      20%  { opacity: 1; }
      100% { opacity: 0; transform: translateX(820px); }
    }

    @media (prefers-reduced-motion: reduce) {
      .ab-svg, .ab-svg * { animation: none !important; }
      .ab-outline { stroke-dashoffset: 0; stroke: ${color}; }
      .ab-liquid { transform: scaleY(1); }
      .ab-draw { stroke-dashoffset: 0; opacity: 1; }
      .ab-atom { opacity: 1; transform: scale(1); }
      .ab-spark, .ab-sheen { display: none; }
    }
  `;

  return (
    <>
      <style>{css}</style>
      <div
        className={`ab-wrap ${interactive ? "is-interactive" : ""}`}
        onMouseEnter={interactive ? () => setHoverKey((n) => n + 1) : undefined}
      >
        <svg
          key={run}
          className="ab-svg"
          width={size}
          height={(size * 594) / 518}
          viewBox="56 56 518 594"
          role={interactive ? "img" : undefined}
          aria-label={interactive ? "Boltzmann logo icon" : undefined}
          aria-hidden={interactive ? undefined : true}
          onClick={interactive ? () => setRun((n) => n + 1) : undefined}
        >
          <defs>
            <clipPath id={clipId}>
              <polygon points={HEX} />
            </clipPath>
            <linearGradient id={sheenId} x1="0" y1="0" x2="1" y2="0">
              <stop offset="0" stopColor="#fff" stopOpacity="0" />
              <stop offset=".5" stopColor="#fff" stopOpacity=".4" />
              <stop offset="1" stopColor="#fff" stopOpacity="0" />
            </linearGradient>
            <linearGradient id={depthId} x1="0" y1="0" x2="1" y2="1">
              <stop offset="0" stopColor="#fff" stopOpacity=".16" />
              <stop offset=".5" stopColor="#fff" stopOpacity="0" />
              <stop offset="1" stopColor="#000" stopOpacity=".22" />
            </linearGradient>
          </defs>

          <g className="ab-box ab-enter">
            <g clipPath={`url(#${clipId})`}>
              <g className="ab-liquid">
                <rect x="56" y="56" width="518" height="594" fill={color} />
                <rect x="56" y="56" width="518" height="594" fill={`url(#${depthId})`} />
              </g>

              <line
                className="ab-draw ab-stem"
                pathLength={1}
                x1={STEM_X}
                y1="90"
                x2={STEM_X}
                y2={BY}
              />

              <path
                className="ab-draw ab-bowl"
                pathLength={1}
                d={`M ${BX - R_MID} ${BY} A ${R_MID} ${R_MID} 0 1 1 ${BX + R_MID} ${BY} A ${R_MID} ${R_MID} 0 1 1 ${BX - R_MID} ${BY}`}
              />
            </g>

            <g clipPath={`url(#${clipId})`}>
              <polygon className="ab-outline" pathLength={1} points={HEX} />
            </g>

            <polygon className="ab-draw ab-mol" pathLength={1} points={MOL_HEX} />
            {ATOMS.map(([x, y], i) => (
              <circle
                key={i}
                className="ab-atom"
                cx={x}
                cy={y}
                r="7.5"
                style={{ animationDelay: `${3.55 + i * 0.15}s` }}
              />
            ))}
            {spark && <polygon className="ab-spark" pathLength={1} points={MOL_HEX} />}

            <g clipPath={`url(#${clipId})`}>
              <g transform="skewX(-18)">
                <rect
                  key={hoverKey}
                  className="ab-sheen"
                  style={{ fill: `url(#${sheenId})` }}
                  x="40"
                  y="40"
                  width="140"
                  height="630"
                />
              </g>
            </g>
          </g>
        </svg>
      </div>
    </>
  );
}
