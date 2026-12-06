import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import Svg, { Circle, Path, Rect } from 'react-native-svg';
import { COLORS } from '../theme';

interface RankWiseLogoProps {
  size?: 'sm' | 'md' | 'lg';
  showWordmark?: boolean;
  subtitle?: string;
}

const SIZES = {
  sm: { icon: 28, title: 17, sub: 10 },
  md: { icon: 34, title: 20, sub: 11 },
  lg: { icon: 44, title: 25, sub: 12 },
} as const;

export function RankWiseLogo({
  size = 'md',
  showWordmark = true,
  subtitle,
}: RankWiseLogoProps) {
  const spec = SIZES[size];

  return (
    <View style={styles.row}>
      <Svg width={spec.icon} height={spec.icon} viewBox="0 0 64 64" fill="none">
        {/* Shield / Leaf Silhouette */}
        <Path
          d="M32 4L56 14V31C56 44.5 45.6 54.8 32 60C18.4 54.8 8 44.5 8 31V14L32 4Z"
          fill={COLORS.navy}
          stroke={COLORS.emeraldLight}
          strokeWidth={3}
          strokeLinejoin="round"
        />
        {/* Subtle leaf vein accent */}
        <Path
          d="M15 41C19 47.5 24.5 52 31.5 55"
          stroke="#10B981"
          strokeOpacity={0.38}
          strokeWidth={2}
          strokeLinecap="round"
        />
        {/* Three ascending comparison bars */}
        <Rect x={18} y={34} width={7} height={14} rx={2.5} fill="#94A3B8" />
        <Rect x={28.5} y={26} width={7} height={22} rx={2.5} fill={COLORS.emeraldLight} />
        <Rect x={39} y={19} width={7} height={29} rx={2.5} fill="#34D399" />
        {/* Check / star accent badge */}
        <Circle cx={45.5} cy={15.5} r={7.5} fill={COLORS.emerald} stroke={COLORS.navy} strokeWidth={1.5} />
        <Path
          d="M42.3 15.6L44.5 17.8L48.9 13.2"
          stroke={COLORS.white}
          strokeWidth={2.1}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </Svg>

      {showWordmark && (
        <View style={styles.textWrap}>
          <View style={styles.wordRow}>
            <Text style={[styles.wordRank, { fontSize: spec.title }]}>Rank</Text>
            <Text style={[styles.wordWise, { fontSize: spec.title }]}>Wise</Text>
          </View>
          {subtitle ? (
            <Text style={[styles.subtitle, { fontSize: spec.sub }]} numberOfLines={1}>
              {subtitle}
            </Text>
          ) : null}
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  row: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  textWrap: {
    justifyContent: 'center',
  },
  wordRow: {
    flexDirection: 'row',
    alignItems: 'baseline',
  },
  wordRank: {
    fontWeight: '800',
    color: COLORS.navy,
    letterSpacing: -0.4,
  },
  wordWise: {
    fontWeight: '800',
    color: COLORS.emerald,
    letterSpacing: -0.4,
  },
  subtitle: {
    color: COLORS.slate,
    fontWeight: '600',
    marginTop: 1,
  },
});
