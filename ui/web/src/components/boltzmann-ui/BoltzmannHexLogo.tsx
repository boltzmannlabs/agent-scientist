interface BoltzmannHexLogoProps {
  className?: string;
  variant?: "icon" | "hero";
}

export function BoltzmannHexLogo({ className, variant = "icon" }: BoltzmannHexLogoProps) {
  const hexStroke = variant === "hero" ? 2.1 : 2.5;
  const lineStroke = variant === "hero" ? 1.45 : 1.7;
  const nodeRadius = variant === "hero" ? 1.65 : 2.0;

  return (
    <svg viewBox="0 0 100 100" className={className} aria-label="Boltzmann Labs logo">
      <polygon
        points="50,4 89.84,27 89.84,73 50,96 10.16,73 10.16,27"
        fill="var(--boltz-purple, #4F1985)"
      />
      <path
        d="M 26.5 17.3 L 37.8 10.7 L 37.8 34.9 A 23.5 23.5 0 1 1 26.5 55 Z"
        fill="var(--boltz-on-purple, #ffffff)"
      />
      <circle cx="50" cy="55" r="12.2" fill="var(--boltz-purple, #4F1985)" />
      <polygon
        points="50,53 56.6,56.8 56.6,64.4 50,68.2 43.4,64.4 43.4,56.8"
        fill="none"
        stroke="var(--boltz-on-purple, #ffffff)"
        strokeWidth={hexStroke}
        strokeLinejoin="round"
      />
      <line
        x1="45.8"
        y1="58.2"
        x2="45.8"
        y2="63.0"
        stroke="var(--boltz-on-purple, #ffffff)"
        strokeWidth={lineStroke}
        strokeLinecap="round"
      />
      <line
        x1="54.2"
        y1="58.2"
        x2="54.2"
        y2="63.0"
        stroke="var(--boltz-on-purple, #ffffff)"
        strokeWidth={lineStroke}
        strokeLinecap="round"
      />
      <circle cx="43.4" cy="56.8" r={nodeRadius} fill="var(--boltz-on-purple, #ffffff)" />
      <circle cx="56.6" cy="56.8" r={nodeRadius} fill="var(--boltz-on-purple, #ffffff)" />
      <circle cx="43.4" cy="64.4" r={nodeRadius} fill="var(--boltz-on-purple, #ffffff)" />
      <circle cx="56.6" cy="64.4" r={nodeRadius} fill="var(--boltz-on-purple, #ffffff)" />
    </svg>
  );
}
