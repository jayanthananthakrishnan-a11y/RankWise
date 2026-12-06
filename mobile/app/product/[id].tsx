import React, { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { type ProductDetail, rankwiseApi } from '../../src/api/client';
import { HabitUpgradeCard } from '../../src/components/HabitUpgradeCard';
import { ProductImage } from '../../src/components/ProductImage';
import { ScientificInsightsCard } from '../../src/components/ScientificInsightsCard';
import { ScoreBadge } from '../../src/components/ScoreBadge';
import { WhereToBuySection } from '../../src/components/WhereToBuySection';
import { useRankwiseState } from '../../src/context/CompareContext';
import { COLORS, formatCategoryLabel } from '../../src/theme';
import { formatVerifiedDate } from '../../src/utils/formatDate';

const NUTRITION_ROWS: Array<{
  key: keyof ProductDetail;
  label: string;
  unit: string;
}> = [
  { key: 'calories_kcal', label: 'Calories', unit: 'kcal' },
  { key: 'total_carbs_g', label: 'Total Carbohydrates', unit: 'g' },
  { key: 'total_sugars_g', label: 'Total Sugars', unit: 'g' },
  { key: 'added_sugars_g', label: 'Added Sugars', unit: 'g' },
  { key: 'protein_g', label: 'Protein', unit: 'g' },
  { key: 'fibre_g', label: 'Dietary Fibre', unit: 'g' },
  { key: 'total_fat_g', label: 'Total Fat', unit: 'g' },
  { key: 'saturated_fat_g', label: 'Saturated Fat', unit: 'g' },
  { key: 'trans_fat_g', label: 'Trans Fat', unit: 'g' },
  { key: 'sodium_mg', label: 'Sodium', unit: 'mg' },
];

export default function ProductDetailScreen() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const router = useRouter();
  const { isInCompare, toggleCompare, compareItems } = useRankwiseState();

  const [product, setProduct] = useState<ProductDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    let active = true;
    setLoading(true);
    rankwiseApi
      .getProductDetail(String(id))
      .then((data) => {
        if (active) {
          setProduct(data);
          setError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Product not found.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [id]);

  if (loading) {
    return (
      <View style={styles.center}>
        <ActivityIndicator size="large" color={COLORS.emerald} />
      </View>
    );
  }

  if (error || !product) {
    return (
      <View style={styles.center}>
        <Text style={styles.errorText}>{error || 'Product unavailable.'}</Text>
      </View>
    );
  }

  const inCompare = isInCompare(product.id);
  const canAddCompare = inCompare || compareItems.length < 4;
  const completenessPct = Math.round((product.completeness_score || 0) * 100);
  const strengths = product.score_breakdown?.strengths || product.ai_pros_cons?.pros || [];
  const weaknesses = product.score_breakdown?.weaknesses || product.ai_pros_cons?.cons || [];
  const missingNotes = product.score_breakdown?.missing_data_notes || [];

  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.content}>
      {/* Hero Card */}
      <View style={styles.card}>
        <View style={styles.heroRow}>
          <ProductImage
            imageUrl={product.image_url}
            category={product.category}
            size={84}
            borderRadius={16}
          />
          <View style={styles.heroInfo}>
            <Text style={styles.brand}>{product.brand}</Text>
            <Text style={styles.title}>{product.name}</Text>
            <View style={styles.tagRow}>
              <View style={styles.pill}>
                <Text style={styles.pillText}>
                  {formatCategoryLabel(product.category)}
                </Text>
              </View>
              {product.category_rank !== null && product.category_total !== null && (
                <View style={styles.rankPill}>
                  <Text style={styles.rankText}>
                    #{product.category_rank} of {product.category_total} in India
                  </Text>
                </View>
              )}
            </View>
          </View>
          <ScoreBadge score={product.rankwise_score} size="lg" showLabel />
        </View>

        {/* Actions */}
        <View style={styles.actionsRow}>
          <Pressable
            onPress={() => toggleCompare(product)}
            disabled={!canAddCompare}
            style={[
              styles.actionBtn,
              inCompare ? styles.actionBtnPrimary : styles.actionBtnOutline,
              !canAddCompare && { opacity: 0.45 },
            ]}
          >
            <Ionicons
              name={inCompare ? 'checkmark-circle' : 'git-compare-outline'}
              size={17}
              color={inCompare ? COLORS.white : COLORS.emerald}
            />
            <Text
              style={[
                styles.actionText,
                inCompare ? styles.actionTextLight : styles.actionTextPrimary,
              ]}
            >
              {inCompare ? 'Added to Compare' : '+ Add to Compare'}
            </Text>
          </Pressable>
        </View>
      </View>

      {/* Completeness & Provenance */}
      <View style={styles.card}>
        <View style={styles.rowBetween}>
          <Text style={styles.sectionTitle}>Data Completeness & Source</Text>
          <Text style={styles.completenessPct}>{completenessPct}%</Text>
        </View>
        <View style={styles.progressTrack}>
          <View style={[styles.progressFill, { width: `${completenessPct}%` }]} />
        </View>
        <View style={styles.freshnessBox}>
          <Ionicons name="alert-circle-outline" size={16} color={COLORS.amberText} />
          <Text style={styles.freshnessText}>
            Source: {product.data_source} • Last verified: {formatVerifiedDate(product.last_verified_at)} — Always cross-check physical label for latest ingredients/allergens.
            {product.barcode ? ` (Barcode: ${product.barcode})` : ''}
          </Text>
        </View>
        {product.ai_summary && <Text style={styles.summaryText}>{product.ai_summary}</Text>}
      </View>

      {/* Standardized Nutrition Table */}
      <View style={styles.card}>
        <View style={styles.rowBetween}>
          <Text style={styles.sectionTitle}>
            Nutrition Facts (per {product.nutrition_unit_basis})
          </Text>
          {product.serving_size_g_ml !== null && (
            <Text style={styles.servingNote}>
              Label serving: {product.serving_size_g_ml}
              {product.nutrition_unit_basis === '100ml' ? 'ml' : 'g'}
            </Text>
          )}
        </View>

        <View style={styles.table}>
          {NUTRITION_ROWS.map((row, idx) => {
            const val = product[row.key] as number | null;
            const isMissing = val === null || val === undefined;
            return (
              <View
                key={row.key}
                style={[styles.tableRow, idx % 2 === 1 && styles.tableRowAlt]}
              >
                <Text style={styles.nutrientLabel}>{row.label}</Text>
                <Text
                  style={[styles.nutrientValue, isMissing && styles.nutrientMissing]}
                >
                  {isMissing ? 'Not listed (N/A)' : `${val} ${row.unit}`}
                </Text>
              </View>
            );
          })}
        </View>
      </View>

      {/* Strengths, Weaknesses & Missing Notes */}
      {(strengths.length > 0 || weaknesses.length > 0 || missingNotes.length > 0) && (
        <View style={styles.card}>
          <Text style={styles.sectionTitle}>Score Breakdown</Text>
          {strengths.map((s, i) => (
            <View key={`s-${i}`} style={styles.bulletRow}>
              <Ionicons name="checkmark-circle" size={16} color={COLORS.emerald} />
              <Text style={styles.bulletText}>{s}</Text>
            </View>
          ))}
          {weaknesses.map((w, i) => (
            <View key={`w-${i}`} style={styles.bulletRow}>
              <Ionicons name="warning" size={16} color={COLORS.amberText} />
              <Text style={styles.bulletText}>{w}</Text>
            </View>
          ))}
          {missingNotes.slice(0, 3).map((m, i) => (
            <View key={`m-${i}`} style={styles.bulletRow}>
              <Ionicons name="help-circle" size={16} color={COLORS.muted} />
              <Text style={styles.bulletMuted}>{m}</Text>
            </View>
          ))}
        </View>
      )}

      {/* Ingredients */}
      <View style={styles.card}>
        <Text style={styles.sectionTitle}>Ingredients & Allergens</Text>
        <Text style={styles.ingredientsText}>
          {product.ingredients_raw || 'Ingredient list not declared in source record.'}
        </Text>
        {product.oils_and_fats && product.oils_and_fats.length > 0 && (
          <Text style={styles.subMeta}>
            Oils & Fats: {product.oils_and_fats.join(', ')}
          </Text>
        )}
        {product.allergens && product.allergens.length > 0 && (
          <Text style={styles.subMeta}>
            Allergens: {product.allergens.join(', ')}
          </Text>
        )}
      </View>

      {/* Actionable Where to Buy & Nearby Stores */}
      <WhereToBuySection brand={product.brand} productName={product.name} />

      {/* Deterministic FSSAI / ICMR-NIN / WHO Insights */}
      <ScientificInsightsCard insights={product.scientific_insights} />

      {/* Level Up Your Habit Ladder */}
      <HabitUpgradeCard ladder={product.habit_ladder} />

      {/* Healthier Similar Alternatives */}
      {product.similar_alternatives.length > 0 && (
        <View style={styles.altSection}>
          <Text style={styles.sectionTitle}>Healthier Similar Alternatives</Text>
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            contentContainerStyle={styles.altRow}
          >
            {product.similar_alternatives.map((alt) => (
              <Pressable
                key={alt.id}
                onPress={() => router.push(`/product/${alt.id}`)}
                style={styles.altCard}
              >
                <View style={styles.altTop}>
                  <ProductImage
                    imageUrl={alt.image_url}
                    category={alt.category}
                    size={46}
                    borderRadius={12}
                  />
                  <ScoreBadge score={alt.rankwise_score} size="sm" />
                </View>
                <Text style={styles.altBrand} numberOfLines={1}>
                  {alt.brand}
                </Text>
                <Text style={styles.altName} numberOfLines={2}>
                  {alt.name}
                </Text>
              </Pressable>
            ))}
          </ScrollView>
        </View>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: COLORS.background,
  },
  content: {
    padding: 14,
    paddingBottom: 36,
    gap: 14,
  },
  center: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    padding: 24,
  },
  errorText: {
    color: COLORS.coralText,
    fontSize: 14,
    fontWeight: '600',
  },
  card: {
    backgroundColor: COLORS.surface,
    borderRadius: 16,
    padding: 15,
    borderWidth: 1,
    borderColor: COLORS.border,
    gap: 10,
  },
  heroRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 12,
  },
  heroInfo: {
    flex: 1,
    gap: 4,
  },
  brand: {
    fontSize: 12,
    fontWeight: '800',
    color: COLORS.emerald,
    textTransform: 'uppercase',
  },
  title: {
    fontSize: 18,
    fontWeight: '800',
    color: COLORS.navy,
    lineHeight: 23,
  },
  tagRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 6,
    marginTop: 4,
  },
  pill: {
    backgroundColor: COLORS.surfaceMuted,
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 8,
  },
  pillText: {
    fontSize: 11,
    fontWeight: '600',
    color: COLORS.slate,
  },
  rankPill: {
    backgroundColor: COLORS.emeraldTint,
    paddingHorizontal: 8,
    paddingVertical: 4,
    borderRadius: 8,
  },
  rankText: {
    fontSize: 11,
    fontWeight: '700',
    color: COLORS.emerald,
  },
  actionsRow: {
    flexDirection: 'row',
    gap: 10,
    marginTop: 4,
  },
  actionBtn: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    paddingVertical: 11,
    borderRadius: 12,
  },
  actionBtnOutline: {
    backgroundColor: COLORS.emeraldTint,
    borderWidth: 1,
    borderColor: COLORS.emeraldBorder,
  },
  actionBtnPrimary: {
    backgroundColor: COLORS.emerald,
  },
  actionBtnNavy: {
    backgroundColor: COLORS.navy,
  },
  actionText: {
    fontSize: 13,
    fontWeight: '700',
  },
  actionTextPrimary: {
    color: COLORS.emerald,
  },
  actionTextLight: {
    color: COLORS.white,
  },
  rowBetween: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 8,
  },
  sectionTitle: {
    fontSize: 15,
    fontWeight: '800',
    color: COLORS.navy,
  },
  completenessPct: {
    fontSize: 14,
    fontWeight: '800',
    color: COLORS.emerald,
  },
  progressTrack: {
    height: 8,
    borderRadius: 4,
    backgroundColor: COLORS.surfaceMuted,
    overflow: 'hidden',
  },
  progressFill: {
    height: '100%',
    backgroundColor: COLORS.emerald,
    borderRadius: 4,
  },
  metaLine: {
    fontSize: 12,
    color: COLORS.muted,
  },
  freshnessBox: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 8,
    backgroundColor: COLORS.amberBg,
    padding: 10,
    borderRadius: 10,
  },
  freshnessText: {
    flex: 1,
    fontSize: 12,
    color: COLORS.amberText,
    fontWeight: '600',
    lineHeight: 17,
  },
  summaryText: {
    fontSize: 13.5,
    color: COLORS.slate,
    lineHeight: 20,
  },
  servingNote: {
    fontSize: 11,
    color: COLORS.muted,
    fontWeight: '600',
  },
  table: {
    borderRadius: 12,
    overflow: 'hidden',
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  tableRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingHorizontal: 12,
    paddingVertical: 9,
    backgroundColor: COLORS.surface,
  },
  tableRowAlt: {
    backgroundColor: COLORS.background,
  },
  nutrientLabel: {
    fontSize: 13,
    fontWeight: '600',
    color: COLORS.navy,
  },
  nutrientValue: {
    fontSize: 13,
    fontWeight: '700',
    color: COLORS.navy,
  },
  nutrientMissing: {
    color: COLORS.muted,
    fontStyle: 'italic',
    fontWeight: '500',
  },
  bulletRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 8,
  },
  bulletText: {
    flex: 1,
    fontSize: 13,
    color: COLORS.slate,
    lineHeight: 19,
  },
  bulletMuted: {
    flex: 1,
    fontSize: 12.5,
    color: COLORS.muted,
    lineHeight: 18,
  },
  ingredientsText: {
    fontSize: 13,
    color: COLORS.slate,
    lineHeight: 19,
  },
  subMeta: {
    fontSize: 12,
    fontWeight: '600',
    color: COLORS.navy,
  },
  altSection: {
    gap: 10,
  },
  altRow: {
    gap: 10,
  },
  altCard: {
    width: 170,
    backgroundColor: COLORS.surface,
    borderRadius: 14,
    padding: 12,
    borderWidth: 1,
    borderColor: COLORS.border,
    gap: 6,
  },
  altTop: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  altBrand: {
    fontSize: 11,
    fontWeight: '700',
    color: COLORS.emerald,
    textTransform: 'uppercase',
  },
  altName: {
    fontSize: 13,
    fontWeight: '700',
    color: COLORS.navy,
    lineHeight: 17,
  },
});
