import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { getScoreStyle } from '../theme';

interface ScoreBadgeProps {
  score: number | null | undefined;
  size?: 'sm' | 'md' | 'lg';
  showLabel?: boolean;
}

export function ScoreBadge({ score, size = 'md', showLabel = false }: ScoreBadgeProps) {
  const { bg, text, label } = getScoreStyle(score);
  const formatted = score !== null && score !== undefined ? Math.round(score).toString() : 'N/A';

  return (
    <View style={styles.wrapper}>
      <View
        style={[
          styles.badge,
          size === 'sm' && styles.badgeSm,
          size === 'lg' && styles.badgeLg,
          { backgroundColor: bg },
        ]}
      >
        <Text
          style={[
            styles.scoreText,
            size === 'sm' && styles.scoreTextSm,
            size === 'lg' && styles.scoreTextLg,
            { color: text },
          ]}
        >
          {formatted}
        </Text>
        {size === 'lg' && (
          <Text style={[styles.outOfText, { color: text }]}>/100</Text>
        )}
      </View>
      {showLabel && (
        <Text style={[styles.labelText, { color: text }]} numberOfLines={1}>
          {label}
        </Text>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  wrapper: {
    alignItems: 'center',
    gap: 4,
  },
  badge: {
    minWidth: 46,
    height: 46,
    borderRadius: 14,
    paddingHorizontal: 10,
    alignItems: 'center',
    justifyContent: 'center',
    flexDirection: 'row',
  },
  badgeSm: {
    minWidth: 38,
    height: 36,
    borderRadius: 10,
    paddingHorizontal: 8,
  },
  badgeLg: {
    minWidth: 74,
    height: 68,
    borderRadius: 18,
    paddingHorizontal: 14,
    alignItems: 'baseline',
    paddingTop: 18,
  },
  scoreText: {
    fontSize: 16,
    fontWeight: '800',
  },
  scoreTextSm: {
    fontSize: 14,
  },
  scoreTextLg: {
    fontSize: 26,
  },
  outOfText: {
    fontSize: 11,
    fontWeight: '700',
    marginLeft: 1,
  },
  labelText: {
    fontSize: 11,
    fontWeight: '700',
  },
});
