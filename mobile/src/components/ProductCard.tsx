import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import type { ProductSummary } from '../api/client';
import { useRankwiseState } from '../context/CompareContext';
import { COLORS, formatCategoryLabel } from '../theme';
import { ProductImage } from './ProductImage';
import { ScoreBadge } from './ScoreBadge';

interface ProductCardProps {
  product: ProductSummary;
  onPress: () => void;
  matchReasons?: string[];
}

export function ProductCard({ product, onPress, matchReasons }: ProductCardProps) {
  const { isInCompare, toggleCompare, compareItems } = useRankwiseState();
  const inCompare = isInCompare(product.id);
  const canAdd = inCompare || compareItems.length < 4;
  const completenessPct = Math.round((product.completeness_score || 0) * 100);

  return (
    <Pressable
      onPress={onPress}
      style={({ pressed }) => [styles.card, pressed && styles.cardPressed]}
    >
      <View style={styles.topRow}>
        <ProductImage imageUrl={product.image_url} category={product.category} size={62} />
        <View style={styles.info}>
          <Text style={styles.brand} numberOfLines={1}>
            {product.brand}
          </Text>
          <Text style={styles.name} numberOfLines={2}>
            {product.name}
          </Text>
          <View style={styles.metaRow}>
            <View style={styles.catPill}>
              <Text style={styles.catText} numberOfLines={1}>
                {formatCategoryLabel(product.category)}
              </Text>
            </View>
            <Text style={styles.completenessText}>
              {completenessPct}% data · per {product.nutrition_unit_basis}
            </Text>
          </View>
        </View>
        <ScoreBadge score={product.rankwise_score} size="md" />
      </View>

      {matchReasons && matchReasons.length > 0 && (
        <View style={styles.reasonsRow}>
          {matchReasons.slice(0, 2).map((reason, idx) => (
            <View key={idx} style={styles.reasonChip}>
              <Ionicons name="checkmark-circle" size={12} color={COLORS.emerald} />
              <Text style={styles.reasonText} numberOfLines={1}>
                {reason}
              </Text>
            </View>
          ))}
        </View>
      )}

      <View style={styles.footer}>
        <Text style={styles.detailsHint}>Tap for nutrition & alternatives</Text>
        <Pressable
          onPress={(e) => {
            e.stopPropagation?.();
            toggleCompare(product);
          }}
          disabled={!canAdd}
          style={[
            styles.compareBtn,
            inCompare && styles.compareBtnActive,
            !canAdd && styles.compareBtnDisabled,
          ]}
        >
          <Ionicons
            name={inCompare ? 'checkmark' : 'git-compare-outline'}
            size={14}
            color={inCompare ? COLORS.white : COLORS.emerald}
          />
          <Text style={[styles.compareBtnText, inCompare && styles.compareBtnTextActive]}>
            {inCompare ? 'In Compare' : '+ Compare'}
          </Text>
        </Pressable>
      </View>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: COLORS.surface,
    borderRadius: 16,
    padding: 14,
    borderWidth: 1,
    borderColor: COLORS.border,
    shadowColor: '#0F172A',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.04,
    shadowRadius: 6,
    elevation: 2,
    gap: 10,
  },
  cardPressed: {
    opacity: 0.94,
    transform: [{ scale: 0.995 }],
  },
  topRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  info: {
    flex: 1,
    gap: 3,
  },
  brand: {
    fontSize: 12,
    fontWeight: '700',
    color: COLORS.emerald,
    textTransform: 'uppercase',
    letterSpacing: 0.4,
  },
  name: {
    fontSize: 15,
    fontWeight: '700',
    color: COLORS.navy,
    lineHeight: 20,
  },
  metaRow: {
    flexDirection: 'row',
    alignItems: 'center',
    flexWrap: 'wrap',
    gap: 6,
    marginTop: 2,
  },
  catPill: {
    backgroundColor: COLORS.surfaceMuted,
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 8,
  },
  catText: {
    fontSize: 11,
    fontWeight: '600',
    color: COLORS.slate,
  },
  completenessText: {
    fontSize: 11,
    color: COLORS.muted,
    fontWeight: '500',
  },
  reasonsRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
  },
  reasonChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: COLORS.emeraldTint,
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 8,
  },
  reasonText: {
    fontSize: 11,
    color: COLORS.emerald,
    fontWeight: '600',
  },
  footer: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    borderTopWidth: 1,
    borderTopColor: COLORS.surfaceMuted,
    paddingTop: 8,
  },
  detailsHint: {
    fontSize: 12,
    color: COLORS.muted,
  },
  compareBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
    paddingHorizontal: 11,
    paddingVertical: 6,
    borderRadius: 10,
    borderWidth: 1,
    borderColor: COLORS.emeraldBorder,
    backgroundColor: COLORS.emeraldTint,
  },
  compareBtnActive: {
    backgroundColor: COLORS.emerald,
    borderColor: COLORS.emerald,
  },
  compareBtnDisabled: {
    opacity: 0.45,
  },
  compareBtnText: {
    fontSize: 12,
    fontWeight: '700',
    color: COLORS.emerald,
  },
  compareBtnTextActive: {
    color: COLORS.white,
  },
});
