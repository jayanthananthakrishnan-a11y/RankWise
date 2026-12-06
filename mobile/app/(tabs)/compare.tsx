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
import { useRouter } from 'expo-router';
import { type CompareResponse, rankwiseApi } from '../../src/api/client';
import { ProductImage } from '../../src/components/ProductImage';
import { ScientificInsightsCard } from '../../src/components/ScientificInsightsCard';
import { ScoreBadge } from '../../src/components/ScoreBadge';
import { WhereToBuySection } from '../../src/components/WhereToBuySection';
import { useRankwiseState } from '../../src/context/CompareContext';
import { COLORS } from '../../src/theme';
import { formatVerifiedDate } from '../../src/utils/formatDate';

export default function CompareScreen() {
  const router = useRouter();
  const { compareItems, removeFromCompare, clearCompare } = useRankwiseState();

  const [comparison, setComparison] = useState<CompareResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const idsKey = compareItems.map((p) => p.id).join(',');

  useEffect(() => {
    if (compareItems.length < 2) {
      setComparison(null);
      setError(null);
      return;
    }

    let active = true;
    setLoading(true);
    setError(null);

    rankwiseApi
      .compareProducts(compareItems.map((p) => p.id))
      .then((res) => {
        if (active) setComparison(res);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Comparison failed.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [idsKey]);

  if (compareItems.length < 2) {
    return (
      <ScrollView style={styles.screen} contentContainerStyle={styles.emptyContainer}>
        <View style={styles.emptyCard}>
          <View style={styles.emptyIcon}>
            <Ionicons name="git-compare-outline" size={32} color={COLORS.emerald} />
          </View>
          <Text style={styles.emptyTitle}>
            {compareItems.length === 0
              ? 'Select 2–4 products to compare'
              : 'Pick at least 1 more product'}
          </Text>
          <Text style={styles.emptyDesc}>
            Tap &ldquo;+ Compare&rdquo; on any product card in Home or Explore to line up standardized per-100g/100ml nutrition, ingredients, and RankWise Scores side by side.
          </Text>

          {compareItems.length === 1 && (
            <View style={styles.queuedChip}>
              <Text style={styles.queuedText} numberOfLines={1}>
                Queued: {compareItems[0].brand} — {compareItems[0].name}
              </Text>
              <Pressable onPress={() => removeFromCompare(compareItems[0].id)}>
                <Ionicons name="close-circle" size={18} color={COLORS.slate} />
              </Pressable>
            </View>
          )}

          <Pressable
            onPress={() => router.push('/(tabs)/explore')}
            style={styles.browseBtn}
          >
            <Text style={styles.browseBtnText}>Browse Indian Products</Text>
          </Pressable>
        </View>
      </ScrollView>
    );
  }

  return (
    <ScrollView style={styles.screen} contentContainerStyle={styles.content}>
      {/* Selected Queue Header */}
      <View style={styles.queueBar}>
        <Text style={styles.queueTitle}>
          Comparing {compareItems.length} Products
        </Text>
        <Pressable onPress={clearCompare}>
          <Text style={styles.clearText}>Clear All</Text>
        </Pressable>
      </View>

      {loading ? (
        <View style={styles.centerCard}>
          <ActivityIndicator size="large" color={COLORS.emerald} />
          <Text style={styles.loadingText}>Computing deterministic comparison...</Text>
        </View>
      ) : error ? (
        <View style={styles.errorCard}>
          <Text style={styles.errorText}>{error}</Text>
        </View>
      ) : comparison ? (
        <>
          {/* Winner Banner */}
          {comparison.winner_name && (
            <View style={styles.winnerCard}>
              <View style={styles.winnerBadge}>
                <Ionicons name="trophy" size={16} color={COLORS.emerald} />
                <Text style={styles.winnerLabel}>HIGHEST RANKWISE SCORE</Text>
              </View>
              <Text style={styles.winnerName}>{comparison.winner_name}</Text>
            </View>
          )}

          {/* Cross-category / Unit warning */}
          {comparison.cross_category_warning && (
            <View style={styles.warnCard}>
              <Ionicons name="information-circle" size={18} color={COLORS.amberText} />
              <Text style={styles.warnText}>{comparison.cross_category_warning}</Text>
            </View>
          )}

          {/* Product Column Cards (Horizontal Scroll for 2-4 products on mobile) */}
          <ScrollView horizontal showsHorizontalScrollIndicator={false}>
            <View style={styles.matrixWrap}>
              {/* Header row with Product cards */}
              <View style={styles.matrixHeaderRow}>
                <View style={styles.metricColHeader}>
                  <Text style={styles.metricHeaderTitle}>Per 100g/ml</Text>
                </View>
                {comparison.products.map((prod) => {
                  const isWinner = prod.id === comparison.winner_product_id;
                  return (
                    <View
                      key={prod.id}
                      style={[
                        styles.prodColHeader,
                        isWinner && styles.prodColHeaderWinner,
                      ]}
                    >
                      <Pressable
                        onPress={() => removeFromCompare(prod.id)}
                        style={styles.removeChip}
                        hitSlop={6}
                      >
                        <Ionicons name="close" size={13} color={COLORS.slate} />
                      </Pressable>
                      <Pressable
                        onPress={() => router.push(`/product/${prod.id}`)}
                        style={{ alignItems: 'center', gap: 6 }}
                      >
                        <ProductImage
                          imageUrl={prod.image_url}
                          category={prod.category}
                          size={48}
                          borderRadius={12}
                        />
                        <Text style={styles.prodBrand} numberOfLines={1}>
                          {prod.brand}
                        </Text>
                        <Text style={styles.prodName} numberOfLines={2}>
                          {prod.name}
                        </Text>
                        <ScoreBadge score={prod.rankwise_score} size="sm" />
                        <Text style={styles.compPct}>
                          {Math.round((prod.completeness_score || 0) * 100)}% data
                        </Text>
                      </Pressable>
                    </View>
                  );
                })}
              </View>

              {/* Nutrient Matrix Rows */}
              {comparison.nutrition_matrix.map((row, idx) => (
                <View
                  key={row.nutrient_key}
                  style={[
                    styles.matrixRow,
                    idx % 2 === 1 && styles.matrixRowAlt,
                  ]}
                >
                  <View style={styles.metricCol}>
                    <Text style={styles.metricName}>{row.label}</Text>
                    <Text style={styles.metricUnit}>({row.unit})</Text>
                  </View>
                  {comparison.products.map((prod) => {
                    const val = row.values_by_product[prod.id];
                    const isBest = row.best_product_ids.includes(prod.id);
                    const isMissing = val === null || val === undefined;
                    return (
                      <View
                        key={prod.id}
                        style={[
                          styles.valCol,
                          isBest && !isMissing && styles.valColBest,
                        ]}
                      >
                        <Text
                          style={[
                            styles.valText,
                            isBest && !isMissing && styles.valTextBest,
                            isMissing && styles.valMissing,
                          ]}
                        >
                          {isMissing ? 'N/A' : val}
                        </Text>
                      </View>
                    );
                  })}
                </View>
              ))}
            </View>
          </ScrollView>

          {/* Deterministic Comparison Breakdown */}
          <View style={styles.explainCard}>
            <View style={styles.explainHeader}>
              <Ionicons name="analytics-outline" size={16} color={COLORS.emerald} />
              <Text style={styles.explainTitle}>Comparison Breakdown</Text>
              <Text style={styles.modelTag}>Deterministic</Text>
            </View>
            <Text style={styles.explainBody}>{comparison.explanation}</Text>
          </View>

          {/* Source & Label Cross-Check Notice */}
          <View style={styles.freshnessCard}>
            <Ionicons name="alert-circle-outline" size={17} color={COLORS.amberText} />
            <View style={{ flex: 1, gap: 4 }}>
              {comparison.products.map((prod) => (
                <Text key={prod.id} style={styles.freshnessText}>
                  {prod.name}: Source: {prod.data_source} • Last verified: {formatVerifiedDate(prod.last_verified_at)} — Always cross-check physical label for latest ingredients/allergens.
                </Text>
              ))}
            </View>
          </View>

          {/* Where to Buy Winner */}
          {(() => {
            const topPick =
              comparison.products.find((p) => p.id === comparison.winner_product_id) ||
              comparison.products[0];
            return topPick ? (
              <WhereToBuySection
                brand={topPick.brand}
                productName={topPick.name}
                heading={`Buy Top Pick: ${topPick.name}`}
              />
            ) : null;
          })()}

          {/* Grounded Scientific Insights */}
          <ScientificInsightsCard
            insights={comparison.scientific_insights}
            disclaimer={comparison.disclaimer}
          />
        </>
      ) : null}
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
    paddingBottom: 32,
    gap: 12,
  },
  emptyContainer: {
    flexGrow: 1,
    justifyContent: 'center',
    padding: 20,
  },
  emptyCard: {
    backgroundColor: COLORS.surface,
    borderRadius: 20,
    padding: 24,
    alignItems: 'center',
    borderWidth: 1,
    borderColor: COLORS.border,
    gap: 12,
  },
  emptyIcon: {
    width: 60,
    height: 60,
    borderRadius: 18,
    backgroundColor: COLORS.emeraldTint,
    alignItems: 'center',
    justifyContent: 'center',
  },
  emptyTitle: {
    fontSize: 18,
    fontWeight: '800',
    color: COLORS.navy,
    textAlign: 'center',
  },
  emptyDesc: {
    fontSize: 13.5,
    color: COLORS.slate,
    textAlign: 'center',
    lineHeight: 20,
  },
  queuedChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: COLORS.surfaceMuted,
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 12,
    maxWidth: '100%',
  },
  queuedText: {
    fontSize: 12.5,
    fontWeight: '600',
    color: COLORS.navy,
    flexShrink: 1,
  },
  browseBtn: {
    backgroundColor: COLORS.emerald,
    paddingHorizontal: 18,
    paddingVertical: 12,
    borderRadius: 12,
    marginTop: 4,
  },
  browseBtnText: {
    color: COLORS.white,
    fontSize: 14,
    fontWeight: '700',
  },
  queueBar: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  queueTitle: {
    fontSize: 16,
    fontWeight: '800',
    color: COLORS.navy,
  },
  clearText: {
    fontSize: 13,
    fontWeight: '700',
    color: COLORS.emerald,
  },
  centerCard: {
    backgroundColor: COLORS.surface,
    borderRadius: 16,
    padding: 28,
    alignItems: 'center',
    gap: 10,
  },
  loadingText: {
    fontSize: 13,
    color: COLORS.slate,
    fontWeight: '600',
  },
  errorCard: {
    backgroundColor: COLORS.coralBg,
    borderRadius: 12,
    padding: 14,
  },
  errorText: {
    color: COLORS.coralText,
    fontSize: 13,
    fontWeight: '600',
  },
  winnerCard: {
    backgroundColor: COLORS.emeraldTint,
    borderWidth: 1,
    borderColor: COLORS.emeraldBorder,
    borderRadius: 16,
    padding: 14,
    gap: 4,
  },
  winnerBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  winnerLabel: {
    fontSize: 11,
    fontWeight: '800',
    color: COLORS.emerald,
    letterSpacing: 0.5,
  },
  winnerName: {
    fontSize: 16,
    fontWeight: '800',
    color: COLORS.navy,
  },
  warnCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: COLORS.amberBg,
    padding: 12,
    borderRadius: 12,
  },
  warnText: {
    flex: 1,
    fontSize: 12.5,
    color: COLORS.amberText,
    fontWeight: '600',
  },
  matrixWrap: {
    backgroundColor: COLORS.surface,
    borderRadius: 16,
    borderWidth: 1,
    borderColor: COLORS.border,
    overflow: 'hidden',
  },
  matrixHeaderRow: {
    flexDirection: 'row',
    borderBottomWidth: 1,
    borderBottomColor: COLORS.border,
    backgroundColor: COLORS.surface,
  },
  metricColHeader: {
    width: 112,
    padding: 12,
    justifyContent: 'flex-end',
    borderRightWidth: 1,
    borderRightColor: COLORS.border,
  },
  metricHeaderTitle: {
    fontSize: 12,
    fontWeight: '800',
    color: COLORS.slate,
  },
  prodColHeader: {
    width: 132,
    padding: 10,
    borderRightWidth: 1,
    borderRightColor: COLORS.surfaceMuted,
    alignItems: 'center',
  },
  prodColHeaderWinner: {
    backgroundColor: '#F0FDF4',
  },
  removeChip: {
    alignSelf: 'flex-end',
    backgroundColor: COLORS.surfaceMuted,
    borderRadius: 10,
    padding: 3,
  },
  prodBrand: {
    fontSize: 10,
    fontWeight: '800',
    color: COLORS.emerald,
    textTransform: 'uppercase',
  },
  prodName: {
    fontSize: 12,
    fontWeight: '700',
    color: COLORS.navy,
    textAlign: 'center',
    minHeight: 32,
  },
  compPct: {
    fontSize: 10,
    color: COLORS.muted,
    fontWeight: '600',
  },
  matrixRow: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: COLORS.surface,
  },
  matrixRowAlt: {
    backgroundColor: COLORS.background,
  },
  metricCol: {
    width: 112,
    paddingHorizontal: 12,
    paddingVertical: 10,
    borderRightWidth: 1,
    borderRightColor: COLORS.border,
  },
  metricName: {
    fontSize: 12,
    fontWeight: '700',
    color: COLORS.navy,
  },
  metricUnit: {
    fontSize: 10.5,
    color: COLORS.muted,
  },
  valCol: {
    width: 132,
    paddingHorizontal: 10,
    paddingVertical: 12,
    alignItems: 'center',
    justifyContent: 'center',
    borderRightWidth: 1,
    borderRightColor: COLORS.surfaceMuted,
  },
  valColBest: {
    backgroundColor: COLORS.emeraldTint,
  },
  valText: {
    fontSize: 13,
    fontWeight: '700',
    color: COLORS.navy,
  },
  valTextBest: {
    color: COLORS.emerald,
    fontWeight: '800',
  },
  valMissing: {
    color: COLORS.muted,
    fontStyle: 'italic',
    fontWeight: '500',
  },
  explainCard: {
    backgroundColor: COLORS.surface,
    borderRadius: 16,
    padding: 15,
    borderWidth: 1,
    borderColor: COLORS.border,
    gap: 8,
  },
  explainHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  explainTitle: {
    flex: 1,
    fontSize: 15,
    fontWeight: '800',
    color: COLORS.navy,
  },
  modelTag: {
    fontSize: 11,
    fontWeight: '700',
    color: COLORS.emerald,
    backgroundColor: COLORS.emeraldTint,
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 8,
  },
  explainBody: {
    fontSize: 13.5,
    color: COLORS.slate,
    lineHeight: 20,
  },
  freshnessCard: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 8,
    backgroundColor: COLORS.amberBg,
    borderRadius: 12,
    padding: 12,
  },
  freshnessText: {
    fontSize: 11.5,
    color: COLORS.amberText,
    fontWeight: '600',
    lineHeight: 17,
  },
});
