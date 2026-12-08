import type { ColorMode } from '@/themes/context';
import type { DashboardTheme } from '@/themes/types';

export interface ViewerThemeTokens {
  isDark: boolean;
  bg: string;
  surface: string;
  surfaceAlt: string;
  text: string;
  textMuted: string;
  border: string;
  borderStrong: string;
  primary: string;
  primaryForeground: string;
  hoverBg: string;
  accentBg: string;
}

export function getViewerThemeTokens(
  theme: DashboardTheme,
  colorMode: ColorMode,
): ViewerThemeTokens {
  const isDark = colorMode !== 'light';
  const { palette, colorOverrides } = theme;
  const bg = palette.background.hex || (isDark ? '#08090c' : '#fafafa');
  const text = palette.midground.hex || (isDark ? '#ffffff' : '#090a0f');
  const surface = colorOverrides?.card ?? (isDark ? '#111217' : '#ffffff');
  const surfaceAlt = colorOverrides?.secondary ?? (isDark ? '#16171d' : '#f3f4f6');
  const border =
    colorOverrides?.border ??
    (isDark ? 'rgba(255, 255, 255, 0.12)' : 'rgba(15, 23, 42, 0.14)');
  const borderStrong = isDark
    ? 'rgba(255, 255, 255, 0.24)'
    : 'rgba(15, 23, 42, 0.26)';
  const primary = colorOverrides?.primary ?? '#4F1985';
  const primaryForeground = colorOverrides?.primaryForeground ?? '#ffffff';
  const textMuted =
    colorOverrides?.mutedForeground ??
    `color-mix(in srgb, ${text} 68%, ${bg})`;
  const hoverBg = `color-mix(in srgb, ${primary} ${isDark ? 18 : 10}%, ${surface})`;
  const accentBg = `color-mix(in srgb, ${primary} ${isDark ? 22 : 12}%, transparent)`;

  return {
    isDark,
    bg,
    surface,
    surfaceAlt,
    text,
    textMuted,
    border,
    borderStrong,
    primary,
    primaryForeground,
    hoverBg,
    accentBg,
  };
}

export function hexToColorInt(hex: string, fallback: number): number {
  const normalized = hex.trim().replace(/^#/, '');
  if (!/^[0-9a-fA-F]{6}$/.test(normalized)) {
    return fallback;
  }
  return Number.parseInt(normalized, 16);
}
