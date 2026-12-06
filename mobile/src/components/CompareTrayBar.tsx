import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { useRankwiseState } from '../context/CompareContext';
import { COLORS } from '../theme';

export function CompareTrayBar() {
  const { compareItems, clearCompare } = useRankwiseState();
  const router = useRouter();

  if (compareItems.length === 0) {
    return null;
  }

  const ready = compareItems.length >= 2;

  return (
    <View style={styles.container}>
      <View style={styles.left}>
        <View style={styles.countBadge}>
          <Text style={styles.countText}>{compareItems.length}/4</Text>
        </View>
        <View style={styles.textWrap}>
          <Text style={styles.title} numberOfLines={1}>
            {ready
              ? 'Ready to compare side by side'
              : 'Pick 1 more product to compare'}
          </Text>
          <Text style={styles.subtitle} numberOfLines={1}>
            {compareItems.map((p) => p.name).join(' · ')}
          </Text>
        </View>
      </View>

      <View style={styles.actions}>
        <Pressable onPress={clearCompare} style={styles.clearBtn} hitSlop={8}>
          <Ionicons name="close" size={16} color={COLORS.slate} />
        </Pressable>
        <Pressable
          onPress={() => router.push('/(tabs)/compare')}
          style={[styles.goBtn, !ready && styles.goBtnWaiting]}
        >
          <Text style={styles.goText}>Compare</Text>
          <Ionicons name="arrow-forward" size={14} color={COLORS.white} />
        </Pressable>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: COLORS.navy,
    marginHorizontal: 14,
    marginBottom: 10,
    paddingHorizontal: 12,
    paddingVertical: 10,
    borderRadius: 16,
    shadowColor: '#0F172A',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.18,
    shadowRadius: 10,
    elevation: 6,
    gap: 10,
  },
  left: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  countBadge: {
    backgroundColor: COLORS.emerald,
    paddingHorizontal: 8,
    paddingVertical: 5,
    borderRadius: 10,
  },
  countText: {
    color: COLORS.white,
    fontSize: 12,
    fontWeight: '800',
  },
  textWrap: {
    flex: 1,
  },
  title: {
    color: COLORS.white,
    fontSize: 13,
    fontWeight: '700',
  },
  subtitle: {
    color: COLORS.muted,
    fontSize: 11,
  },
  actions: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  clearBtn: {
    width: 28,
    height: 28,
    borderRadius: 14,
    backgroundColor: '#1E293B',
    alignItems: 'center',
    justifyContent: 'center',
  },
  goBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: COLORS.emerald,
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 10,
  },
  goBtnWaiting: {
    backgroundColor: '#334155',
  },
  goText: {
    color: COLORS.white,
    fontSize: 12,
    fontWeight: '700',
  },
});
