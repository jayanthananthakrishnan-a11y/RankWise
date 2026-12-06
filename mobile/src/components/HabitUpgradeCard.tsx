import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import type { HabitUpgradeLadder } from '../api/client';
import { COLORS } from '../theme';

interface HabitUpgradeCardProps {
  ladder: HabitUpgradeLadder | null | undefined;
}

export function HabitUpgradeCard({ ladder }: HabitUpgradeCardProps) {
  if (!ladder) return null;

  return (
    <View style={styles.card}>
      <View style={styles.header}>
        <View style={styles.iconWrap}>
          <Ionicons name="trending-up" size={16} color={COLORS.emerald} />
        </View>
        <View style={{ flex: 1 }}>
          <Text style={styles.eyebrow}>LEVEL UP YOUR HABIT</Text>
          <Text style={styles.title}>{ladder.headline}</Text>
        </View>
      </View>

      <View style={styles.steps}>
        <View style={styles.stepRow}>
          <View style={[styles.stepDot, styles.dotStart]}>
            <Text style={styles.stepNum}>1</Text>
          </View>
          <View style={styles.stepContent}>
            <Text style={styles.stepLabel}>Common Baseline</Text>
            <Text style={styles.stepText}>{ladder.starting_point}</Text>
          </View>
        </View>

        <View style={styles.stepRow}>
          <View style={[styles.stepDot, styles.dotSwap]}>
            <Text style={[styles.stepNum, { color: COLORS.infoText }]}>2</Text>
          </View>
          <View style={styles.stepContent}>
            <Text style={styles.stepLabel}>Better Packaged Swap</Text>
            <Text style={styles.stepText}>{ladder.better_packaged_swap}</Text>
          </View>
        </View>

        <View style={styles.stepRow}>
          <View style={[styles.stepDot, styles.dotWhole]}>
            <Text style={[styles.stepNum, { color: COLORS.white }]}>3</Text>
          </View>
          <View style={styles.stepContent}>
            <Text style={[styles.stepLabel, { color: COLORS.emerald }]}>
              Whole-Food / Fresh Upgrade
            </Text>
            <Text style={styles.stepText}>{ladder.whole_food_upgrade}</Text>
          </View>
        </View>
      </View>

      <View style={styles.tipBox}>
        <Ionicons name="bulb-outline" size={15} color={COLORS.emerald} />
        <Text style={styles.tipText}>{ladder.practical_tip}</Text>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: COLORS.surface,
    borderRadius: 16,
    padding: 15,
    borderWidth: 1,
    borderColor: COLORS.emeraldBorder,
    gap: 12,
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  iconWrap: {
    width: 34,
    height: 34,
    borderRadius: 10,
    backgroundColor: COLORS.emeraldTint,
    alignItems: 'center',
    justifyContent: 'center',
  },
  eyebrow: {
    fontSize: 10,
    fontWeight: '800',
    color: COLORS.emerald,
    letterSpacing: 0.6,
  },
  title: {
    fontSize: 15,
    fontWeight: '800',
    color: COLORS.navy,
  },
  steps: {
    gap: 10,
  },
  stepRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 10,
  },
  stepDot: {
    width: 24,
    height: 24,
    borderRadius: 12,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 2,
  },
  dotStart: {
    backgroundColor: COLORS.surfaceMuted,
  },
  dotSwap: {
    backgroundColor: COLORS.infoBg,
  },
  dotWhole: {
    backgroundColor: COLORS.emerald,
  },
  stepNum: {
    fontSize: 12,
    fontWeight: '800',
    color: COLORS.slate,
  },
  stepContent: {
    flex: 1,
    gap: 1,
  },
  stepLabel: {
    fontSize: 11.5,
    fontWeight: '800',
    color: COLORS.slate,
    textTransform: 'uppercase',
  },
  stepText: {
    fontSize: 13,
    color: COLORS.navy,
    lineHeight: 18,
  },
  tipBox: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 8,
    backgroundColor: COLORS.emeraldTint,
    padding: 10,
    borderRadius: 10,
  },
  tipText: {
    flex: 1,
    fontSize: 12,
    color: COLORS.navy,
    lineHeight: 17,
    fontWeight: '600',
  },
});
