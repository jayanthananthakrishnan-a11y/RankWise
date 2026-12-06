import React, { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import {
  type ProductSummary,
  type ShelfCompareResponse,
  rankwiseApi,
} from '../src/api/client';
import { ProductImage } from '../src/components/ProductImage';
import { ScientificInsightsCard } from '../src/components/ScientificInsightsCard';
import { ScoreBadge } from '../src/components/ScoreBadge';
import { COLORS, formatCategoryLabel } from '../src/theme';

interface ShelfSlot {
  key: string;
  text: string;
  productId?: string;
}

const QUICK_SHELF_EXAMPLE = [
  'Lays Magic Masala',
  'Kurkure',
  'Too Yumm Baked Multigrain',
];

export default function ShelfCompareScreen() {
  const router = useRouter();
  const [slots, setSlots] = useState<ShelfSlot[]>([
    { key: '1', text: '' },
    { key: '2', text: '' },
    { key: '3', text: '' },
  ]);
  const [focusedKey, setFocusedKey] = useState<string | null>(null);
  const [suggestions, setSuggestions] = useState<ProductSummary[]>([]);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<ShelfCompareResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const activeSlot = slots.find((s) => s.key === focusedKey);
  const activeText = activeSlot?.text.trim() || '';

  useEffect(() => {
    if (!focusedKey || activeText.length < 2 || activeSlot?.productId) {
      setSuggestions([]);
      return;
    }
    const timer = setTimeout(() => {
      rankwiseApi
        .getProducts({ q: activeText, market: 'IN', limit: 5 })
        .then((res) => setSuggestions(res.items))
        .catch(() => setSuggestions([]));
    }, 220);
    return () => clearTimeout(timer);
  }, [focusedKey, activeText, activeSlot?.productId]);

  const updateSlotText = (key: string, text: string) => {
    setSlots((prev) =>
      prev.map((s) => (s.key === key ? { ...s, text, productId: undefined } : s))
    );
  };

  const selectSuggestion = (key: string, prod: ProductSummary) => {
    setSlots((prev) =>
      prev.map((s) =>
        s.key === key
          ? { ...s, text: `${prod.brand} — ${prod.name}`, productId: prod.id }
          : s
      )
    );
    setSuggestions([]);
    setFocusedKey(null);
  };

  const addSlot = () => {
    if (slots.length >= 6) return;
    setSlots((prev) => [...prev, { key: String(Date.now()), text: '' }]);
  };

  const removeSlot = (key: string) => {
    if (slots.length <= 2) return;
    setSlots((prev) => prev.filter((s) => s.key !== key));
  };

  const handleCompareShelf = async (overrideSlots?: ShelfSlot[]) => {
    const source = overrideSlots || slots;
    const valid = source.filter((s) => s.text.trim().length >= 2 || s.productId);
    if (valid.length < 2) {
      setError('Enter at least 2 shelf items to compare.');
      return;
    }

    setLoading(true);
    setError(null);
    setSuggestions([]);
    setFocusedKey(null);
    try {
      const resp = await rankwiseApi.shelfCompare(
        valid.map((s) =>
          s.productId ? { product_id: s.productId, query: s.text } : { query: s.text.trim() }
        ),
        'IN'
      );
      setResult(resp);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Shelf comparison failed.');
    } finally {
      setLoading(false);
    }
  };

  const runExample = () => {
    const filled: ShelfSlot[] = QUICK_SHELF_EXAMPLE.map((txt, idx) => ({
      key: String(idx + 1),
      text: txt,
    }));
    setSlots(filled);
    handleCompareShelf(filled);
  };

  return (
    <ScrollView
      style={styles.screen}
      contentContainerStyle={styles.content}
      keyboardShouldPersistTaps="handled"
    >
      <View style={styles.heroCard}>
        <Text style={styles.title}>Compare What&apos;s on the Shop Shelf</Text>
        <Text style={styles.subtitle}>
          Enter 2–6 items sitting in front of you—packets, cold drinks, tubs, bars, or jars. If an exact flavour isn&apos;t in our catalog, RankWise transparently flags its closest sibling.
        </Text>

        <View style={styles.slotsWrap}>
          {slots.map((slot, index) => (
            <View key={slot.key} style={styles.slotGroup}>
              <Text style={styles.slotLabel}>Item {index + 1}</Text>
              <View style={styles.inputRow}>
                <View style={styles.numBadge}>
                  <Text style={styles.numText}>{index + 1}</Text>
                </View>
                <TextInput
                  value={slot.text}
                  onFocus={() => setFocusedKey(slot.key)}
                  onChangeText={(txt) => updateSlotText(slot.key, txt)}
                  placeholder="Type a product or brand name..."
                  placeholderTextColor={COLORS.muted}
                  style={styles.input}
                />
                {slot.productId && (
                  <Ionicons name="checkmark-circle" size={18} color={COLORS.emerald} />
                )}
                {slots.length > 2 && (
                  <Pressable onPress={() => removeSlot(slot.key)} hitSlop={8}>
                    <Ionicons name="trash-outline" size={18} color={COLORS.muted} />
                  </Pressable>
                )}
              </View>

              {focusedKey === slot.key && suggestions.length > 0 && (
                <View style={styles.dropdown}>
                  {suggestions.map((item) => (
                    <Pressable
                      key={item.id}
                      onPress={() => selectSuggestion(slot.key, item)}
                      style={styles.suggestionRow}
                    >
                      <View style={{ flex: 1 }}>
                        <Text style={styles.suggName} numberOfLines={1}>
                          {item.brand} — {item.name}
                        </Text>
                        <Text style={styles.suggMeta}>
                          {formatCategoryLabel(item.category)}
                        </Text>
                      </View>
                      <ScoreBadge score={item.rankwise_score} size="sm" />
                    </Pressable>
                  ))}
                </View>
              )}
            </View>
          ))}
        </View>

        <View style={styles.controlsRow}>
          {slots.length < 6 && (
            <Pressable onPress={addSlot} style={styles.addBtn}>
              <Ionicons name="add" size={16} color={COLORS.emerald} />
              <Text style={styles.addBtnText}>Add Item ({slots.length}/6)</Text>
            </Pressable>
          )}
          <Pressable onPress={runExample} style={styles.exampleBtn}>
            <Text style={styles.exampleText}>Try Chips Shelf Example</Text>
          </Pressable>
        </View>

        <Pressable
          onPress={() => handleCompareShelf()}
          disabled={loading}
          style={styles.rankBtn}
        >
          {loading ? (
            <ActivityIndicator size="small" color={COLORS.white} />
          ) : (
            <>
              <Ionicons name="podium-outline" size={18} color={COLORS.white} />
              <Text style={styles.rankBtnText}>Rank Shelf Options</Text>
            </>
          )}
        </Pressable>
      </View>

      {error && (
        <View style={styles.errorCard}>
          <Text style={styles.errorText}>{error}</Text>
        </View>
      )}

      {!result && !loading && (
        <View style={styles.guideCard}>
          <View style={styles.guideHeader}>
            <Ionicons name="bulb-outline" size={18} color={COLORS.emerald} />
            <Text style={styles.guideTitle}>How Shelf Compare Works Best</Text>
          </View>

          <View style={styles.guidePoint}>
            <View style={styles.guideDot} />
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={styles.guidePointTitle}>Compare Like-with-Like</Text>
              <Text style={styles.guidePointBody}>
                For the fairest comparison, compare similar products within the{' '}
                <Text style={styles.guideBold}>same category</Text>—for example, try comparing 2–6 cold drinks like Maaza, Fanta, and Paper Boat Coconut Water, or 2–6 snacks like Lay&apos;s, Kurkure, and Too Yumm, since each category is graded on its own tailored nutritional criteria.
              </Text>
            </View>
          </View>

          <View style={styles.guidePoint}>
            <View style={styles.guideDot} />
            <View style={{ flex: 1, gap: 2 }}>
              <Text style={styles.guidePointTitle}>How Closest-Sibling Matching Works</Text>
              <Text style={styles.guidePointBody}>
                If an exact flavour or pack size isn&apos;t in our 708-product Indian database yet, RankWise automatically matches the closest available sibling from that brand/category and clearly flags it.
              </Text>
            </View>
          </View>
        </View>
      )}

      {result && (
        <>
          <View style={styles.summaryCard}>
            <Text style={styles.summaryTitle}>Shelf Ranking Summary</Text>
            <Text style={styles.summaryBody}>{result.summary}</Text>
          </View>

          <View style={styles.resultsList}>
            {result.ranked_items.map((item, idx) => {
              const prod = item.product;
              const isBest = idx === 0 && item.shelf_rank === 1;
              return (
                <Pressable
                  key={`${item.input_query}-${idx}`}
                  onPress={() => {
                    if (prod) router.push(`/product/${prod.id}`);
                  }}
                  disabled={!prod}
                  style={[styles.resultCard, isBest && styles.resultCardBest]}
                >
                  <View style={styles.resultTop}>
                    <View style={[styles.rankCircle, isBest && styles.rankCircleBest]}>
                      <Text style={[styles.rankNum, isBest && { color: COLORS.white }]}>
                        {item.shelf_rank ? `#${item.shelf_rank}` : '—'}
                      </Text>
                    </View>
                    {prod ? (
                      <ProductImage
                        imageUrl={prod.image_url}
                        category={prod.category}
                        size={54}
                        borderRadius={12}
                      />
                    ) : null}
                    <View style={{ flex: 1, gap: 2 }}>
                      <Text style={styles.inputLabel} numberOfLines={1}>
                        Entered: &ldquo;{item.input_query}&rdquo;
                      </Text>
                      <Text style={styles.prodTitle} numberOfLines={2}>
                        {prod ? `${prod.brand} — ${prod.name}` : 'No catalog match'}
                      </Text>
                      <View style={styles.matchBadgeRow}>
                        <View
                          style={[
                            styles.matchBadge,
                            item.match_type === 'exact'
                              ? styles.badgeExact
                              : item.match_type === 'closest_sibling'
                              ? styles.badgeSibling
                              : styles.badgeUnmatched,
                          ]}
                        >
                          <Text
                            style={[
                              styles.matchBadgeText,
                              item.match_type === 'exact'
                                ? { color: COLORS.emerald }
                                : item.match_type === 'closest_sibling'
                                ? { color: COLORS.amberText }
                                : { color: COLORS.coralText },
                            ]}
                          >
                            {item.match_type === 'exact'
                              ? 'Exact Match'
                              : item.match_type === 'closest_sibling'
                              ? 'Closest Sibling'
                              : 'Unmatched'}
                          </Text>
                        </View>
                      </View>
                    </View>
                    {prod && <ScoreBadge score={prod.rankwise_score} size="md" />}
                  </View>

                  {item.matched_note && (
                    <Text style={styles.noteText}>{item.matched_note}</Text>
                  )}
                </Pressable>
              );
            })}
          </View>

          <ScientificInsightsCard
            insights={result.scientific_insights}
            disclaimer={result.disclaimer}
          />
        </>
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
    padding: 16,
    paddingBottom: 36,
    gap: 14,
  },
  heroCard: {
    backgroundColor: COLORS.surface,
    borderRadius: 18,
    padding: 16,
    borderWidth: 1,
    borderColor: COLORS.border,
    gap: 12,
  },
  title: {
    fontSize: 20,
    fontWeight: '800',
    color: COLORS.navy,
  },
  subtitle: {
    fontSize: 13.5,
    color: COLORS.slate,
    lineHeight: 19,
  },
  slotsWrap: {
    gap: 10,
  },
  slotGroup: {
    gap: 5,
  },
  slotLabel: {
    fontSize: 11.5,
    fontWeight: '700',
    color: COLORS.slate,
    marginLeft: 2,
  },
  inputRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: COLORS.surfaceMuted,
    borderRadius: 12,
    paddingHorizontal: 10,
    paddingVertical: 8,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  numBadge: {
    width: 24,
    height: 24,
    borderRadius: 12,
    backgroundColor: COLORS.navy,
    alignItems: 'center',
    justifyContent: 'center',
  },
  numText: {
    color: COLORS.white,
    fontSize: 12,
    fontWeight: '800',
  },
  input: {
    flex: 1,
    fontSize: 14,
    color: COLORS.navy,
  },
  dropdown: {
    backgroundColor: COLORS.surface,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: COLORS.border,
    overflow: 'hidden',
  },
  suggestionRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 10,
    paddingHorizontal: 12,
    paddingVertical: 9,
    borderBottomWidth: 1,
    borderBottomColor: COLORS.surfaceMuted,
  },
  suggName: {
    fontSize: 13,
    fontWeight: '700',
    color: COLORS.navy,
  },
  suggMeta: {
    fontSize: 11,
    color: COLORS.muted,
  },
  controlsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    flexWrap: 'wrap',
    gap: 8,
  },
  addBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: COLORS.emeraldTint,
    paddingHorizontal: 10,
    paddingVertical: 7,
    borderRadius: 10,
  },
  addBtnText: {
    fontSize: 12.5,
    fontWeight: '700',
    color: COLORS.emerald,
  },
  exampleBtn: {
    paddingHorizontal: 10,
    paddingVertical: 7,
  },
  exampleText: {
    fontSize: 12.5,
    fontWeight: '700',
    color: COLORS.slate,
    textDecorationLine: 'underline',
  },
  rankBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    backgroundColor: COLORS.emerald,
    paddingVertical: 13,
    borderRadius: 12,
  },
  rankBtnText: {
    color: COLORS.white,
    fontSize: 15,
    fontWeight: '800',
  },
  errorCard: {
    backgroundColor: COLORS.coralBg,
    padding: 12,
    borderRadius: 12,
  },
  errorText: {
    color: COLORS.coralText,
    fontSize: 13,
    fontWeight: '600',
  },
  summaryCard: {
    backgroundColor: COLORS.emeraldTint,
    borderRadius: 16,
    padding: 14,
    borderWidth: 1,
    borderColor: COLORS.emeraldBorder,
    gap: 4,
  },
  summaryTitle: {
    fontSize: 12,
    fontWeight: '800',
    color: COLORS.emerald,
    textTransform: 'uppercase',
  },
  summaryBody: {
    fontSize: 14,
    fontWeight: '700',
    color: COLORS.navy,
    lineHeight: 20,
  },
  resultsList: {
    gap: 10,
  },
  resultCard: {
    backgroundColor: COLORS.surface,
    borderRadius: 16,
    padding: 13,
    borderWidth: 1,
    borderColor: COLORS.border,
    gap: 8,
  },
  resultCardBest: {
    borderColor: COLORS.emerald,
    borderWidth: 1.5,
  },
  resultTop: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  rankCircle: {
    width: 34,
    height: 34,
    borderRadius: 17,
    backgroundColor: COLORS.surfaceMuted,
    alignItems: 'center',
    justifyContent: 'center',
  },
  rankCircleBest: {
    backgroundColor: COLORS.emerald,
  },
  rankNum: {
    fontSize: 13,
    fontWeight: '800',
    color: COLORS.navy,
  },
  inputLabel: {
    fontSize: 11,
    color: COLORS.muted,
    fontWeight: '600',
  },
  prodTitle: {
    fontSize: 14,
    fontWeight: '800',
    color: COLORS.navy,
  },
  matchBadgeRow: {
    flexDirection: 'row',
    marginTop: 2,
  },
  matchBadge: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 6,
  },
  badgeExact: {
    backgroundColor: COLORS.emeraldTint,
  },
  badgeSibling: {
    backgroundColor: COLORS.amberBg,
  },
  badgeUnmatched: {
    backgroundColor: COLORS.coralBg,
  },
  matchBadgeText: {
    fontSize: 10.5,
    fontWeight: '800',
  },
  noteText: {
    fontSize: 12,
    color: COLORS.amberText,
    fontWeight: '600',
    backgroundColor: COLORS.amberBg,
    padding: 8,
    borderRadius: 8,
  },
  guideCard: {
    backgroundColor: COLORS.surface,
    borderRadius: 16,
    padding: 16,
    borderWidth: 1,
    borderColor: COLORS.emeraldBorder,
    gap: 12,
  },
  guideHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 7,
  },
  guideTitle: {
    fontSize: 14.5,
    fontWeight: '800',
    color: COLORS.navy,
  },
  guidePoint: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 10,
  },
  guideDot: {
    width: 7,
    height: 7,
    borderRadius: 3.5,
    backgroundColor: COLORS.emerald,
    marginTop: 6,
  },
  guidePointTitle: {
    fontSize: 13,
    fontWeight: '700',
    color: COLORS.navy,
  },
  guidePointBody: {
    fontSize: 12.5,
    lineHeight: 18,
    color: COLORS.slate,
  },
  guideBold: {
    fontWeight: '700',
    color: COLORS.navy,
  },
});
