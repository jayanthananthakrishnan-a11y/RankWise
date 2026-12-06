/**
 * Rankwise UI Design Tokens
 * Clean white/slate surfaces, emerald accents, dark navy typography (PRD Section 8.1).
 */

export const COLORS = {
  background: '#F8FAFC',
  surface: '#FFFFFF',
  surfaceMuted: '#F1F5F9',
  border: '#E2E8F0',

  navy: '#0F172A',
  slate: '#475569',
  muted: '#94A3B8',

  emerald: '#059669',
  emeraldLight: '#10B981',
  emeraldTint: '#ECFDF5',
  emeraldBorder: '#A7F3D0',

  infoBg: '#E0F2FE',
  infoText: '#0369A1',

  amberBg: '#FEF3C7',
  amberText: '#B45309',

  coralBg: '#FEE2E2',
  coralText: '#B91C1C',

  white: '#FFFFFF',
} as const;

export const CATEGORY_ICONS: Record<string, { icon: string; tint: string; bg: string }> = {
  chocolate_and_confectionery: { icon: 'sparkles', tint: '#7C2D12', bg: '#FFEDD5' },
  biscuits_and_cookies: { icon: 'cafe', tint: '#92400E', bg: '#FEF3C7' },
  chips_and_savoury: { icon: 'flame', tint: '#B45309', bg: '#FEF9C3' },
  ice_cream_and_frozen_desserts: { icon: 'snow', tint: '#0369A1', bg: '#E0F2FE' },
  packaged_beverages: { icon: 'water', tint: '#047857', bg: '#D1FAE5' },
  breakfast_cereals_and_bars: { icon: 'sunny', tint: '#4338CA', bg: '#E0E7FF' },
  dairy_and_spreads: { icon: 'nutrition', tint: '#0F766E', bg: '#CCFBF1' },
  instant_and_ready_to_eat: { icon: 'restaurant', tint: '#9F1239', bg: '#FFE4E6' },
};

export function getScoreStyle(score: number | null | undefined): {
  bg: string;
  text: string;
  label: string;
} {
  if (score === null || score === undefined) {
    return { bg: COLORS.surfaceMuted, text: COLORS.slate, label: 'Unscored' };
  }
  if (score >= 75) {
    return { bg: COLORS.emeraldTint, text: COLORS.emerald, label: 'Stronger Pick' };
  }
  if (score >= 50) {
    return { bg: COLORS.infoBg, text: COLORS.infoText, label: 'Balanced Option' };
  }
  if (score >= 30) {
    return { bg: COLORS.amberBg, text: COLORS.amberText, label: 'Moderate Trade-offs' };
  }
  return { bg: COLORS.coralBg, text: COLORS.coralText, label: 'Higher Sugar/Salt/Fat' };
}

export function formatCategoryLabel(slug: string): string {
  return slug
    .split('_')
    .map((w) => (w === 'and' ? '&' : w.charAt(0).toUpperCase() + w.slice(1)))
    .join(' ');
}
