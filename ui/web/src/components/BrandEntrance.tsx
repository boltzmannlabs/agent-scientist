import { useEffect, useState, type ReactNode } from 'react';
import { useLocation } from 'react-router';
import AnimatedB from '@/components/boltzmann-ui/AnimatedB';
import AnimatedLogo from '@/components/boltzmann-ui/AnimatedLogo';
import { useTheme } from '@/themes';
import { BrandEntranceActiveContext, BrandEntranceContext } from './brand-entrance-context';
import './brand-entrance.css';

interface BrandEntranceProps { children: ReactNode }

// Total duration fits AnimatedLogo phases:
// B animates (0 -> 4.45s), B slides left (4.5 -> 5.5s), letters draw & fill (5.3 -> ~7.1s), fade out (7.4 -> 8.05s).
const FULL_REVEAL_MS = 7400;
const FULL_FINISH_MS = 8050;
// Icon-only entrance on non-chat pages plays the AnimatedB draw + sheen phase cleanly.
const ICON_REVEAL_MS = 4450;
const ICON_FINISH_MS = 5100;

export function BrandEntrance({ children }: BrandEntranceProps) {
  const location = useLocation();
  const { colorMode } = useTheme();
  const [fullIntro, setFullIntro] = useState(() =>
    ['/', '/chat'].includes(location.pathname) && !new URLSearchParams(location.search).has('resume'));
  const [visible, setVisible] = useState(true);
  const [revealing, setRevealing] = useState(false);

  useEffect(() => {
    const onPlayB = () => {
      setFullIntro(false);
      setRevealing(false);
      setVisible(true);
    };
    window.addEventListener('boltz:play-b-intro', onPlayB);
    return () => window.removeEventListener('boltz:play-b-intro', onPlayB);
  }, []);

  useEffect(() => {
    if (!visible) return;
    const reduced = typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(prefers-reduced-motion: reduce)')
      : null;
    if (reduced?.matches) {
      setVisible(false);
      return;
    }

    const revealMs = fullIntro ? FULL_REVEAL_MS : ICON_REVEAL_MS;
    const finishMs = fullIntro ? FULL_FINISH_MS : ICON_FINISH_MS;
    const revealTimer = window.setTimeout(() => setRevealing(true), revealMs);
    const finishTimer = window.setTimeout(() => setVisible(false), finishMs);
    const finish = () => setVisible(false);
    const onKey = (event: KeyboardEvent) => { if (event.key === 'Escape') finish(); };
    const onMotion = () => { if (reduced?.matches) finish(); };

    window.addEventListener('keydown', onKey);
    reduced?.addEventListener('change', onMotion);

    return () => {
      window.clearTimeout(revealTimer);
      window.clearTimeout(finishTimer);
      window.removeEventListener('keydown', onKey);
      reduced?.removeEventListener('change', onMotion);
    };
  }, [fullIntro, visible]);

  const isLight = colorMode === 'light';

  return (
    <BrandEntranceActiveContext.Provider value={visible}>
    <BrandEntranceContext.Provider value={visible && !revealing}>
      <div
        className={`brand-app ${visible && !revealing ? 'brand-app--entering' : ''}`}
        inert={visible}
        aria-hidden={visible || undefined}
      >
        {children}
      </div>
      {visible && (
        <div
          className={`brand-entrance ${isLight ? 'is-light' : 'is-dark'} ${revealing ? 'brand-entrance--revealing' : ''}`}
          role="region"
          aria-label="Boltzmann intro animation"
        >
          <div className="brand-entrance__stage">
            {fullIntro ? (
              <AnimatedLogo height={160} mode={isLight ? 'light' : 'dark'} />
            ) : (
              <AnimatedB size={150} interactive={false} sheenDelay="3.5s" />
            )}
          </div>
          {/* <button
            type="button"
            className="brand-entrance__skip"
            onClick={() => setVisible(false)}
          >
            Skip intro <span aria-hidden="true">→</span>
          </button> */}
        </div>
      )}
    </BrandEntranceContext.Provider>
    </BrandEntranceActiveContext.Provider>
  );
}
