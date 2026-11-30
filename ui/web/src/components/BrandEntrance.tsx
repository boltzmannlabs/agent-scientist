import { useEffect, useState, type ReactNode } from 'react';
import { useLocation } from 'react-router';
import AnimatedLogo from '@/components/boltzmann-ui/AnimatedLogo';
import { useTheme } from '@/themes';
import { BrandEntranceContext } from './brand-entrance-context';
import './brand-entrance.css';

interface BrandEntranceProps { children: ReactNode }

// Total duration fits AnimatedLogo phases:
// B animates (0 -> 4.45s), B slides left (4.5 -> 5.5s), letters draw & fill (5.3 -> ~7.1s), fade out (7.4 -> 8.05s).
const REVEAL_MS = 7400;
const FINISH_MS = 8050;

export function BrandEntrance({ children }: BrandEntranceProps) {
  const location = useLocation();
  const { colorMode } = useTheme();
  // Explicit session/admin links retain their destination and skip the welcome.
  const [visible, setVisible] = useState(() =>
    ['/', '/chat'].includes(location.pathname) && !new URLSearchParams(location.search).has('resume'));
  const [revealing, setRevealing] = useState(false);

  useEffect(() => {
    if (!visible) return;
    const reduced = typeof window !== 'undefined' && typeof window.matchMedia === 'function'
      ? window.matchMedia('(prefers-reduced-motion: reduce)')
      : null;
    if (reduced?.matches) {
      setVisible(false);
      return;
    }

    const revealTimer = window.setTimeout(() => setRevealing(true), REVEAL_MS);
    const finishTimer = window.setTimeout(() => setVisible(false), FINISH_MS);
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
  }, [visible]);

  const isLight = colorMode === 'light';

  return (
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
            <AnimatedLogo height={160} mode={isLight ? 'light' : 'dark'} />
          </div>
          <button
            type="button"
            className="brand-entrance__skip"
            onClick={() => setVisible(false)}
          >
            Skip intro <span aria-hidden="true">→</span>
          </button>
        </div>
      )}
    </BrandEntranceContext.Provider>
  );
}
