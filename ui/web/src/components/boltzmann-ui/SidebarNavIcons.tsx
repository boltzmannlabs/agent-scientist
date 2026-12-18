import { useEffect } from "react";
import type { ComponentType, ReactNode } from "react";
import { motion, useAnimation, useReducedMotion } from "framer-motion";
import type { Variants } from "framer-motion";
import { BoltzmannHexLogo } from "./BoltzmannHexLogo";

const SIDEBAR_SVG_CSS = `
.boltz-svg-wrap {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 15px;
  height: 15px;
  flex-shrink: 0;
}
.boltz-svg-ico {
  width: 15px;
  height: 15px;
  overflow: visible;
  display: block;
}
`;

export function SidebarNavIconStyles() {
  return <style>{SIDEBAR_SVG_CSS}</style>;
}

const EASE: [number, number, number, number] = [0.22, 1, 0.36, 1];
const BACK = { duration: 0.2 };

const draw: Variants = {
  normal: { pathLength: 1, opacity: 1, transition: BACK },
  animate: (delay: number = 0) => ({
    pathLength: [0, 1],
    opacity: [0, 1],
    transition: {
      duration: 0.55,
      delay,
      ease: EASE,
      opacity: { duration: 0.15, delay },
    },
  }),
};

const drawSlide = (x: number, y: number): Variants => ({
  normal: { pathLength: 1, opacity: 1, x: 0, y: 0, transition: BACK },
  animate: (delay: number = 0) => ({
    pathLength: [0, 1],
    opacity: [0, 1],
    x: [x, 0],
    y: [y, 0],
    transition: {
      duration: 0.5,
      delay,
      ease: EASE,
      opacity: { duration: 0.15, delay },
    },
  }),
});

const slide = (x: number, y: number): Variants => ({
  normal: { x: 0, y: 0, opacity: 1, transition: BACK },
  animate: (delay: number = 0) => ({
    x: [x, 0],
    y: [y, 0],
    opacity: [0, 1],
    transition: { duration: 0.45, delay, ease: EASE },
  }),
});

const pop: Variants = {
  normal: { scale: 1, transition: BACK },
  animate: (delay: number = 0) => ({
    scale: [1, 1.3, 1],
    transition: { duration: 0.45, delay, ease: EASE },
  }),
};

const hop: Variants = {
  normal: { y: 0, scale: 1, transition: BACK },
  animate: (delay: number = 0) => ({
    y: [0, -2.6, 0],
    scale: [1, 1.25, 1],
    transition: { duration: 0.5, delay, ease: EASE },
  }),
};

const wiggle: Variants = {
  normal: { rotate: 0, transition: BACK },
  animate: (delay: number = 0) => ({
    rotate: [0, -14, 10, -4, 0],
    transition: { duration: 0.7, delay, ease: "easeInOut" },
  }),
};

const lift: Variants = {
  normal: { y: 0, transition: BACK },
  animate: {
    y: [0, -1.6, 0],
    transition: { duration: 0.5, ease: EASE },
  },
};

const blink: Variants = {
  normal: { opacity: 1, transition: BACK },
  animate: (delay: number = 0) => ({
    opacity: [1, 0, 1, 0, 1],
    transition: { duration: 0.7, delay },
  }),
};

const bar = (to: number): Variants => ({
  normal: { y2: to, transition: BACK },
  animate: (delay: number = 0) => ({
    y2: [19.9, to],
    transition: { duration: 0.55, delay, ease: EASE },
  }),
});

const spin: Variants = {
  normal: { rotate: 0, transition: { type: "spring", stiffness: 180, damping: 20 } },
  animate: {
    rotate: [0, 90],
    transition: { duration: 0.7, ease: EASE },
  },
};

const sweep: Variants = {
  normal: { rotate: 0, opacity: 1, transition: BACK },
  animate: {
    rotate: [-270, 0],
    opacity: [0, 1],
    transition: { duration: 0.75, delay: 0.15, ease: EASE },
  },
};

const burst: Variants = {
  normal: { scale: 1, rotate: 0, transition: BACK },
  animate: {
    scale: [1, 1.2, 1],
    rotate: [0, -16, 10, 0],
    transition: { duration: 0.6, ease: EASE },
  },
};

type Controls = ReturnType<typeof useAnimation>;

interface IconProps {
  controls: Controls;
}

function Svg({ controls, children }: { controls: Controls; children: ReactNode }) {
  return (
    <motion.svg
      animate={controls}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      className="boltz-svg-ico"
      aria-hidden="true"
    >
      {children}
    </motion.svg>
  );
}

const ChatIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.path
      d="M21 14a3 3 0 0 1-3 3H8l-5 4V6a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3z"
      variants={draw}
      custom={0}
    />
    {[8.5, 12, 15.5].map((cx, i) => (
      <motion.circle
        key={cx}
        cx={cx}
        cy={10}
        r={0.9}
        fill="currentColor"
        stroke="none"
        variants={hop}
        custom={0.3 + i * 0.1}
      />
    ))}
  </Svg>
);

const SessionsIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.rect x="3" y="4" width="18" height="16" rx="2.5" variants={draw} custom={0} />
    <motion.path d="M7.5 10l3 2.5-3 2.5" variants={drawSlide(-3, 0)} custom={0.25} />
    <motion.line x1="12.5" y1="15" x2="16.5" y2="15" variants={blink} custom={0.55} />
  </Svg>
);

const FilesIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.g variants={lift}>
      <motion.path
        d="M3 7a2 2 0 0 1 2-2h4.2l2 2.2H19a2 2 0 0 1 2 2V18a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"
        variants={draw}
        custom={0}
      />
      <motion.line x1="7.5" y1="12.5" x2="16.5" y2="12.5" variants={draw} custom={0.3} />
    </motion.g>
  </Svg>
);

const AnalyticsIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.line x1="6.5" y1="20" x2="6.5" y2="13" strokeWidth={2.4} variants={bar(13)} custom={0} />
    <motion.line x1="12" y1="20" x2="12" y2="5.5" strokeWidth={2.4} variants={bar(5.5)} custom={0.09} />
    <motion.line x1="17.5" y1="20" x2="17.5" y2="9.5" strokeWidth={2.4} variants={bar(9.5)} custom={0.18} />
  </Svg>
);

const ModelsIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.rect x="6" y="6" width="12" height="12" rx="2" variants={draw} custom={0} />
    <motion.rect x="9.5" y="9.5" width="5" height="5" rx="0.8" variants={pop} custom={0.25} />
    <motion.path
      d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"
      variants={draw}
      custom={0.2}
    />
  </Svg>
);

const SkillsIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.g variants={pop} custom={0.35}>
      <motion.path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z" variants={draw} custom={0} />
      <motion.path d="M12 12l8-4.5M12 12v9M12 12L4 7.5" variants={draw} custom={0.25} />
    </motion.g>
  </Svg>
);

const PluginsIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.g variants={wiggle} custom={0.4}>
      <motion.path
        d="M14.5 3a2.2 2.2 0 0 1 2.2 2.2V7H19a2 2 0 0 1 2 2v3h-1.8a2.2 2.2 0 0 0 0 4.4H21v2.6a2 2 0 0 1-2 2h-3v-1.8a2.2 2.2 0 0 0-4.4 0V21H6a2 2 0 0 1-2-2v-3.2h1.6a2.2 2.2 0 0 0 0-4.4H4V9a2 2 0 0 1 2-2h6.3V5.2A2.2 2.2 0 0 1 14.5 3z"
        variants={draw}
        custom={0}
      />
    </motion.g>
  </Svg>
);

const McpIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.path d="M12 22v-5" variants={slide(0, 4)} custom={0.1} />
    <motion.path d="M9 8V3" variants={slide(0, -4)} custom={0} />
    <motion.path d="M15 8V3" variants={slide(0, -4)} custom={0.08} />
    <motion.path
      d="M18 8H6a1 1 0 0 0-1 1v3a5 5 0 0 0 5 5h4a5 5 0 0 0 5-5V9a1 1 0 0 0-1-1z"
      variants={draw}
      custom={0.1}
    />
  </Svg>
);

const CronIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.circle cx="12" cy="12" r="9" variants={draw} custom={0} />
    <motion.g variants={sweep}>
      <circle cx="12" cy="12" r="5" fill="none" stroke="none" />
      <path d="M12 7v5l3.2 2" />
    </motion.g>
  </Svg>
);

const ChannelsIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.circle cx="12" cy="12" r="1.8" fill="currentColor" stroke="none" variants={pop} custom={0} />
    <motion.path d="M8.5 15.5a5 5 0 0 1 0-7M15.5 8.5a5 5 0 0 1 0 7" variants={draw} custom={0.15} />
    <motion.path d="M5.6 18.4a9 9 0 0 1 0-12.8M18.4 5.6a9 9 0 0 1 0 12.8" variants={draw} custom={0.3} />
  </Svg>
);

const WebhooksIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.path
      d="M18 16.98h-5.99c-1.1 0-1.95.94-2.48 1.9A4 4 0 0 1 2 17c.01-.7.2-1.4.57-2"
      variants={draw}
      custom={0}
    />
    <motion.path
      d="m6 17 3.13-5.78c.53-.97.1-2.18-.5-3.1a4 4 0 1 1 6.89-4.06"
      variants={draw}
      custom={0.15}
    />
    <motion.path
      d="m12 6 3.13 5.73C15.66 12.7 16.9 13 18 13a4 4 0 0 1 0 8"
      variants={draw}
      custom={0.3}
    />
  </Svg>
);

const PairingIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.path
      d="M12 22s8-3.8 8-10V5.5L12 2.5 4 5.5V12c0 6.2 8 10 8 10z"
      variants={draw}
      custom={0}
    />
    <motion.g variants={pop} custom={0.5}>
      <motion.path d="M9 12.2l2.1 2.1 4-4.2" variants={draw} custom={0.35} />
    </motion.g>
  </Svg>
);

const ProfilesIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.circle cx="9.5" cy="7.5" r="3.4" variants={pop} custom={0} />
    <motion.path d="M16 20v-1.8a3.8 3.8 0 0 0-3.8-3.8H6.8A3.8 3.8 0 0 0 3 18.2V20" variants={draw} custom={0.1} />
    <motion.path
      d="M21 20v-1.8a3.5 3.5 0 0 0-2.6-3.4M16.5 4.3a3.4 3.4 0 0 1 0 6.4"
      variants={drawSlide(-3, 0)}
      custom={0.3}
    />
  </Svg>
);

const ConfigIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.g variants={spin}>
      <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.26.6.85 1 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
    </motion.g>
    <motion.circle cx="12" cy="12" r="3" variants={pop} custom={0.2} />
  </Svg>
);

const EnvIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.g variants={wiggle} custom={0.45}>
      <motion.circle cx="7.5" cy="15.5" r="4.5" variants={draw} custom={0} />
      <motion.path d="M10.8 12.2L20 3M16.5 6.5l2.5 2.5" variants={draw} custom={0.2} />
    </motion.g>
  </Svg>
);

const LogsIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.path
      d="M14 2H7a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7z"
      variants={draw}
      custom={0}
    />
    <motion.path d="M14 2v5h5" variants={draw} custom={0.15} />
    <motion.line x1="9" y1="12" x2="15" y2="12" variants={draw} custom={0.3} />
    <motion.line x1="9" y1="16" x2="13.5" y2="16" variants={draw} custom={0.42} />
  </Svg>
);

const SystemIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.g variants={wiggle} custom={0.4}>
      <motion.path
        d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.6-3.6a5.8 5.8 0 0 1-7.6 7.6l-6.6 6.6a2 2 0 1 1-2.8-2.8l6.6-6.6a5.8 5.8 0 0 1 7.6-7.6z"
        variants={draw}
        custom={0}
      />
    </motion.g>
  </Svg>
);

const ManualIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.g variants={pop} custom={0.4}>
      <motion.path d="M2 5.5A2.5 2.5 0 0 1 4.5 3H11v17H4.5A2.5 2.5 0 0 0 2 22z" variants={draw} custom={0} />
      <motion.path d="M22 5.5A2.5 2.5 0 0 0 19.5 3H13v17h6.5A2.5 2.5 0 0 1 22 22z" variants={draw} custom={0.18} />
    </motion.g>
  </Svg>
);

const ScienceIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.path
      d="M10 2v7.31c0 .38-.14.74-.39 1.02L4.7 16.9A2 2 0 0 0 6.3 20h11.4a2 2 0 0 0 1.6-3.1l-4.9-6.57a1.5 1.5 0 0 1-.4-1.02V2"
      variants={draw}
      custom={0}
    />
    <motion.path d="M8.5 2h7" variants={draw} custom={0.18} />
    <motion.path d="M7.2 15.5h9.6" variants={draw} custom={0.28} />
    <motion.circle cx="10.2" cy="12.5" r="0.85" fill="currentColor" stroke="none" variants={hop} custom={0.35} />
    <motion.circle cx="13.8" cy="13.5" r="0.85" fill="currentColor" stroke="none" variants={hop} custom={0.45} />
  </Svg>
);

const ActivityIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.g variants={pop} custom={0.35}>
      <motion.path d="M22 12h-4l-3 9L9 3l-3 9H2" variants={draw} custom={0} />
    </motion.g>
  </Svg>
);

const SparklesIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.path
      d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"
      variants={draw}
      custom={0}
    />
    <motion.path d="M18.5 3.5v3M17 5h3" variants={pop} custom={0.25} />
    <motion.path d="M5 18.5v2M4 19.5h2" variants={pop} custom={0.35} />
  </Svg>
);

const GlobeIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.circle cx="12" cy="12" r="9" variants={draw} custom={0} />
    <motion.path d="M3 12h18" variants={draw} custom={0.18} />
    <motion.path d="M12 3a13.5 13.5 0 0 1 0 18M12 3a13.5 13.5 0 0 0 0 18" variants={draw} custom={0.3} />
  </Svg>
);

const DatabaseIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.ellipse cx="12" cy="5.5" rx="7.5" ry="2.5" variants={draw} custom={0} />
    <motion.path d="M4.5 12c0 1.4 3.4 2.5 7.5 2.5s7.5-1.1 7.5-2.5" variants={draw} custom={0.18} />
    <motion.path d="M4.5 5.5v13c0 1.4 3.4 2.5 7.5 2.5s7.5-1.1 7.5-2.5v-13" variants={draw} custom={0.3} />
  </Svg>
);

const ZapIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.g variants={pop} custom={0.3}>
      <motion.path d="M13 2 4 14h7l-1 8 9-12h-7z" variants={draw} custom={0} />
    </motion.g>
  </Svg>
);

const HeartIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.g variants={pop} custom={0.3}>
      <motion.path
        d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7z"
        variants={draw}
        custom={0}
      />
    </motion.g>
  </Svg>
);

const StarIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.g variants={burst} custom={0.25}>
      <motion.path
        d="M12 2.8l2.8 5.7 6.3.9-4.5 4.4 1.1 6.3-5.7-3-5.7 3 1.1-6.3-4.5-4.4 6.3-.9z"
        variants={draw}
        custom={0}
      />
    </motion.g>
  </Svg>
);

const CodeIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.path d="M8.5 8 4 12l4.5 4" variants={drawSlide(2, 0)} custom={0} />
    <motion.path d="M15.5 8 20 12l-4.5 4" variants={drawSlide(-2, 0)} custom={0.1} />
    <motion.path d="M13.5 5.5l-3 13" variants={draw} custom={0.25} />
  </Svg>
);

const EyeIcon = ({ controls }: IconProps) => (
  <Svg controls={controls}>
    <motion.path d="M2 12s3.8-6.5 10-6.5S22 12 22 12s-3.8 6.5-10 6.5S2 12 2 12z" variants={draw} custom={0} />
    <motion.circle cx="12" cy="12" r="2.8" variants={pop} custom={0.25} />
  </Svg>
);

const ICONS: Record<string, ComponentType<IconProps>> = {
  "/chat": ChatIcon,
  "/sessions": SessionsIcon,
  "/files": FilesIcon,
  "/analytics": AnalyticsIcon,
  "/models": ModelsIcon,
  "/skills": SkillsIcon,
  "/science": ScienceIcon,
  "/plugins": PluginsIcon,
  "/mcp": McpIcon,
  "/cron": CronIcon,
  "/channels": ChannelsIcon,
  "/webhooks": WebhooksIcon,
  "/pairing": PairingIcon,
  "/profiles": ProfilesIcon,
  "/config": ConfigIcon,
  "/env": EnvIcon,
  "/logs": LogsIcon,
  "/system": SystemIcon,
  "/manual": ManualIcon,
};

const PLUGIN_ICONS: Record<string, ComponentType<IconProps>> = {
  Activity: ActivityIcon,
  BarChart3: AnalyticsIcon,
  Clock: CronIcon,
  Code: CodeIcon,
  Cpu: ModelsIcon,
  Database: DatabaseIcon,
  Eye: EyeIcon,
  FileText: LogsIcon,
  FlaskConical: ScienceIcon,
  FolderOpen: FilesIcon,
  Globe: GlobeIcon,
  Heart: HeartIcon,
  KeyRound: EnvIcon,
  MessageSquare: ChatIcon,
  Package: SkillsIcon,
  Puzzle: PluginsIcon,
  Settings: ConfigIcon,
  Shield: PairingIcon,
  Sparkles: SparklesIcon,
  Star: StarIcon,
  Terminal: SessionsIcon,
  Users: ProfilesIcon,
  Wrench: SystemIcon,
  Zap: ZapIcon,
};

interface SidebarNavIconProps {
  path: string;
  iconName?: string;
  animTick: number;
  fallbackIcon: ComponentType<{ className?: string }>;
}

export function SidebarNavIcon({
  path,
  iconName,
  animTick,
  fallbackIcon: FallbackIcon,
}: SidebarNavIconProps) {
  const controls = useAnimation();
  const reduceMotion = useReducedMotion();

  useEffect(() => {
    if (animTick <= 0 || reduceMotion) return;
    controls.set("normal");
    void controls.start("animate");
  }, [animTick, controls, reduceMotion]);

  const Icon = ICONS[path] ?? (iconName ? PLUGIN_ICONS[iconName] : undefined);

  let content: ReactNode;
  if (path === "/boltzmann") {
    content = (
      <motion.span
        animate={controls}
        variants={burst}
        className="inline-flex h-[15px] w-[15px] items-center justify-center"
      >
        <BoltzmannHexLogo />
      </motion.span>
    );
  } else if (Icon) {
    content = <Icon controls={controls} />;
  } else {
    content = (
      <motion.span
        animate={controls}
        variants={pop}
        className="inline-flex h-[15px] w-[15px] items-center justify-center"
      >
        <FallbackIcon className="h-[15px] w-[15px]" />
      </motion.span>
    );
  }

  return (
    <span className="boltz-svg-wrap">
      {content}
    </span>
  );
}
