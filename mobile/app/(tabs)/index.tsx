import React, { useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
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
  API_BASE_URL,
  type CategoryMetadata,
  type CravingResponse,
  type ProductSummary,
  rankwiseApi,
} from '../../src/api/client';
import { CategoryIcon, CATEGORY_THEMES } from '../../src/components/CategoryIcon';
import { CompareTrayBar } from '../../src/components/CompareTrayBar';
import { HabitUpgradeCard } from '../../src/components/HabitUpgradeCard';
import { ProductCard } from '../../src/components/ProductCard';
import { ScoreBadge } from '../../src/components/ScoreBadge';
import { useRankwiseState } from '../../src/context/CompareContext';
import { COLORS, formatCategoryLabel } from '../../src/theme';

const QUICK_CRAVINGS = [
  'Hot & spicy snack',
  'Creamy ice cream',
  'Something chocolatey and crunchy',
  'Refreshing drink without too much sugar',
];

type CravingSortMode = 'score_desc' | 'score_asc' | 'name_asc';

const CRAVING_PAGE_SIZE = 25;

export default function HomeScreen() {
  const router = useRouter();
  const { setExploreCategory, recentSearches, recordSearch, clearRecentSearches } =
    useRankwiseState();

  const [query, setQuery] = useState('');
  const [searchFocused, setSearchFocused] = useState(false);
  const [typeahead, setTypeahead] = useState<ProductSummary[]>([]);

  const [categories, setCategories] = useState<CategoryMetadata[]>([]);
  const [loadingCats, setLoadingCats] = useState(true);
  const [catError, setCatError] = useState<string | null>(null);

  const [cravingLoading, setCravingLoading] = useState(false);
  const [cravingLoadingMore, setCravingLoadingMore] = useState(false);
  const [cravingResult, setCravingResult] = useState<CravingResponse | null>(null);
  const [cravingError, setCravingError] = useState<string | null>(null);
  const [cravingCategory, setCravingCategory] = useState<string | null>(null);
  const [cravingSort, setCravingSort] = useState<CravingSortMode>('score_desc');
  const [activeCravingQuery, setActiveCravingQuery] = useState('');
  const cravingReqSeqRef = useRef(0);

  useEffect(() => {
    let active = true;
    rankwiseApi
      .getCategories()
      .then((data) => {
        if (active) {
          setCategories(data);
          setCatError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setCatError(
            err instanceof Error
              ? `${err.message} (${API_BASE_URL})`
              : 'Could not reach RankWise API.'
          );
        }
      })
      .finally(() => {
        if (active) setLoadingCats(false);
      });
    return () => {
      active = false;
    };
  }, []);

  // Debounced Blinkit/Zomato-style live autocomplete suggestions
  useEffect(() => {
    const trimmed = query.trim();
    if (!searchFocused || trimmed.length < 2) {
      setTypeahead([]);
      return;
    }
    const timer = setTimeout(() => {
      rankwiseApi
        .getProducts({ q: trimmed, market: 'IN', limit: 5 })
        .then((res) => setTypeahead(res.items))
        .catch(() => setTypeahead([]));
    }, 220);
    return () => clearTimeout(timer);
  }, [query, searchFocused]);

  const runCravingQuery = async (opts: {
    targetQuery: string;
    category: string | null;
    sortBy: CravingSortMode;
    offset?: number;
    append?: boolean;
  }) => {
    const clean = opts.targetQuery.trim();
    if (clean.length < 2) return;

    const reqSeq = ++cravingReqSeqRef.current;

    if (opts.append) setCravingLoadingMore(true);
    else setCravingLoading(true);
    setCravingError(null);

    try {
      const res = await rankwiseApi.searchCraving({
        query: clean,
        market: 'IN',
        category: opts.category || undefined,
        sort_by: opts.sortBy,
        limit: CRAVING_PAGE_SIZE,
        offset: opts.offset || 0,
      });
      if (reqSeq !== cravingReqSeqRef.current) return;
      setCravingResult((prev) => {
        if (opts.append && prev) {
          const seenIds = new Set(prev.results.map((item) => item.product.id));
          const merged = [
            ...prev.results,
            ...res.results.filter((item) => !seenIds.has(item.product.id)),
          ];
          return { ...res, results: merged };
        }
        return res;
      });
    } catch (err) {
      if (reqSeq !== cravingReqSeqRef.current) return;
      setCravingError(
        err instanceof Error ? err.message : 'Unable to search cravings right now.'
      );
    } finally {
      if (reqSeq === cravingReqSeqRef.current) {
        setCravingLoading(false);
        setCravingLoadingMore(false);
      }
    }
  };

  const handleCravingSearch = async (textOverride?: string) => {
    const target = (textOverride ?? query).trim();
    if (target.length < 2) return;
    if (textOverride) setQuery(textOverride);

    setSearchFocused(false);
    setTypeahead([]);
    recordSearch(target);
    setActiveCravingQuery(target);
    setCravingCategory(null);
    setCravingSort('score_desc');
    setCravingResult(null);
    await runCravingQuery({
      targetQuery: target,
      category: null,
      sortBy: 'score_desc',
      offset: 0,
      append: false,
    });
  };

  const handleCravingFilterChange = (nextCategory: string | null, nextSort: CravingSortMode) => {
    if (!activeCravingQuery) return;
    setCravingCategory(nextCategory);
    setCravingSort(nextSort);
    runCravingQuery({
      targetQuery: activeCravingQuery,
      category: nextCategory,
      sortBy: nextSort,
      offset: 0,
      append: false,
    });
  };

  const handleCategoryPress = (categorySlug: string) => {
    setExploreCategory(categorySlug);
    router.push('/(tabs)/explore');
  };

  const totalCatalogCount = categories.reduce((sum, c) => sum + (c.product_count || 0), 0);
  const categoryCountEntries = cravingResult?.category_counts
    ? Object.entries(cravingResult.category_counts).sort((a, b) => b[1] - a[1])
    : [];
  const totalAllCravingCategories = categoryCountEntries.reduce((sum, [, cnt]) => sum + cnt, 0);

  const headerContent = (
    <View style={styles.headerBlock}>
      <View style={styles.heroCard}>
        <View style={styles.brandRow}>
          <View style={styles.brandPill}>
            <Ionicons name="leaf" size={14} color={COLORS.emerald} />
            <Text style={styles.brandPillText}>INDIA FOOD INTELLIGENCE</Text>
          </View>
        </View>
        <Text style={styles.heading}>What are you craving today?</Text>
        <Text style={styles.subheading}>
          Don&apos;t give up what you love — discover comparatively smarter picks across Indian packaged foods.
        </Text>

        <View style={styles.searchBox}>
          <Ionicons name="search" size={18} color={COLORS.muted} />
          <TextInput
            value={query}
            onFocus={() => setSearchFocused(true)}
            onChangeText={setQuery}
            placeholder="e.g. hot & spicy, creamy, ice cream, chocolatey..."
            placeholderTextColor={COLORS.muted}
            style={styles.input}
            returnKeyType="search"
            onSubmitEditing={() => handleCravingSearch()}
          />
          {query.length > 0 && (
            <Pressable
              onPress={() => {
                setQuery('');
                setActiveCravingQuery('');
                setCravingCategory(null);
                setTypeahead([]);
                setCravingResult(null);
              }}
              hitSlop={8}
            >
              <Ionicons name="close-circle" size={18} color={COLORS.muted} />
            </Pressable>
          )}
          <Pressable
            onPress={() => handleCravingSearch()}
            disabled={cravingLoading || query.trim().length < 2}
            style={[
              styles.searchBtn,
              query.trim().length < 2 && styles.searchBtnDisabled,
            ]}
          >
            {cravingLoading ? (
              <ActivityIndicator size="small" color={COLORS.white} />
            ) : (
              <Text style={styles.searchBtnText}>Rank</Text>
            )}
          </Pressable>
        </View>

        {/* Instant Typeahead Dropdown */}
        {typeahead.length > 0 && (
          <View style={styles.typeaheadBox}>
            {typeahead.map((item) => (
              <Pressable
                key={item.id}
                onPress={() => {
                  setTypeahead([]);
                  setSearchFocused(false);
                  recordSearch(item.name);
                  router.push(`/product/${item.id}`);
                }}
                style={styles.typeaheadRow}
              >
                <View style={{ flex: 1 }}>
                  <Text style={styles.typeaheadName} numberOfLines={1}>
                    {item.brand} — {item.name}
                  </Text>
                  <Text style={styles.typeaheadMeta}>
                    {formatCategoryLabel(item.category)}
                  </Text>
                </View>
                <ScoreBadge score={item.rankwise_score} size="sm" />
              </Pressable>
            ))}
          </View>
        )}

        {/* Recent Searches */}
        {recentSearches.length > 0 && (
          <View style={styles.recentWrap}>
            <View style={styles.recentHeader}>
              <Text style={styles.recentLabel}>RECENT SEARCHES</Text>
              <Pressable onPress={clearRecentSearches}>
                <Text style={styles.recentClear}>Clear</Text>
              </Pressable>
            </View>
            <ScrollView
              horizontal
              showsHorizontalScrollIndicator={false}
              contentContainerStyle={styles.chipsRow}
            >
              {recentSearches.map((term) => (
                <Pressable
                  key={term}
                  onPress={() => handleCravingSearch(term)}
                  style={styles.recentChip}
                >
                  <Ionicons name="time-outline" size={12} color={COLORS.slate} />
                  <Text style={styles.recentChipText}>{term}</Text>
                </Pressable>
              ))}
            </ScrollView>
          </View>
        )}

        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.chipsRow}
        >
          {QUICK_CRAVINGS.map((chip) => (
            <Pressable
              key={chip}
              onPress={() => handleCravingSearch(chip)}
              style={({ pressed }) => [styles.chip, pressed && { opacity: 0.8 }]}
            >
              <Text style={styles.chipText}>{chip}</Text>
            </Pressable>
          ))}
        </ScrollView>
      </View>

      {/* At a Shop? Shelf Compare Entry Card */}
      <Pressable
        onPress={() => router.push('/shelf-compare')}
        style={({ pressed }) => [styles.shelfCard, pressed && { opacity: 0.92 }]}
      >
        <View style={styles.shelfIcon}>
          <Ionicons name="storefront-outline" size={24} color={COLORS.white} />
        </View>
        <View style={{ flex: 1, gap: 2 }}>
          <Text style={styles.shelfEyebrow}>IN-STORE HELPER</Text>
          <Text style={styles.shelfTitle}>At a Shop? Compare What&apos;s on the Shelf</Text>
          <Text style={styles.shelfSub}>
            Enter 2–6 items in front of you and instantly see the best pick.
          </Text>
        </View>
        <Ionicons name="chevron-forward" size={20} color={COLORS.emerald} />
      </Pressable>

      {cravingError && (
        <View style={styles.errorCard}>
          <Ionicons name="alert-circle" size={18} color={COLORS.coralText} />
          <Text style={styles.errorText}>{cravingError}</Text>
        </View>
      )}

      {cravingResult && (
        <View style={styles.resultsControls}>
          <View style={styles.sectionHeader}>
            <View style={{ flex: 1 }}>
              <Text style={styles.sectionTitle}>
                Matching Products ({cravingResult.total_matches})
              </Text>
              <Text style={styles.intentText}>
                {cravingResult.interpreted_intent.intent_summary}
              </Text>
            </View>
            <Pressable
              onPress={() => {
                setCravingResult(null);
                setActiveCravingQuery('');
              }}
            >
              <Text style={styles.clearLink}>Clear</Text>
            </Pressable>
          </View>

          {/* Sort Controls */}
          <View style={styles.sortRow}>
            {(
              [
                { key: 'score_desc', label: 'Best First' },
                { key: 'score_asc', label: 'Lowest First' },
                { key: 'name_asc', label: 'A–Z' },
              ] as const
            ).map((opt) => {
              const active = cravingSort === opt.key;
              return (
                <Pressable
                  key={opt.key}
                  onPress={() => handleCravingFilterChange(cravingCategory, opt.key)}
                  style={[styles.sortPill, active && styles.sortPillActive]}
                >
                  <Text style={[styles.sortPillText, active && styles.sortPillTextActive]}>
                    {opt.label}
                  </Text>
                </Pressable>
              );
            })}
          </View>

          {/* Category Filter Pills (only categories present in matches) */}
          {categoryCountEntries.length > 1 && (
            <ScrollView
              horizontal
              showsHorizontalScrollIndicator={false}
              contentContainerStyle={styles.chipsRow}
            >
              <Pressable
                onPress={() => handleCravingFilterChange(null, cravingSort)}
                style={[styles.catFilterPill, cravingCategory === null && styles.catFilterActive]}
              >
                <Text
                  style={[
                    styles.catFilterText,
                    cravingCategory === null && styles.catFilterTextActive,
                  ]}
                >
                  All ({totalAllCravingCategories})
                </Text>
              </Pressable>
              {categoryCountEntries.map(([catSlug, cnt]) => {
                const active = cravingCategory === catSlug;
                return (
                  <Pressable
                    key={catSlug}
                    onPress={() =>
                      handleCravingFilterChange(active ? null : catSlug, cravingSort)
                    }
                    style={[styles.catFilterPill, active && styles.catFilterActive]}
                  >
                    <Text style={[styles.catFilterText, active && styles.catFilterTextActive]}>
                      {formatCategoryLabel(catSlug)} ({cnt})
                    </Text>
                  </Pressable>
                );
              })}
            </ScrollView>
          )}

          {cravingResult.results.length === 0 && (
            <View style={styles.emptyCard}>
              <Text style={styles.emptyText}>
                No matching Indian products found for that craving. Try clearing your category filter or browsing below!
              </Text>
            </View>
          )}
        </View>
      )}
    </View>
  );

  const footerContent = (
    <View style={styles.footerBlock}>
      {cravingResult && cravingResult.results.length < cravingResult.total_matches && (
        <Pressable
          onPress={() =>
            runCravingQuery({
              targetQuery: activeCravingQuery,
              category: cravingCategory,
              sortBy: cravingSort,
              offset: cravingResult.results.length,
              append: true,
            })
          }
          disabled={cravingLoadingMore}
          style={styles.loadMoreBtn}
        >
          {cravingLoadingMore ? (
            <ActivityIndicator size="small" color={COLORS.emerald} />
          ) : (
            <Text style={styles.loadMoreText}>
              Load more ({cravingResult.results.length} of {cravingResult.total_matches})
            </Text>
          )}
        </Pressable>
      )}

      {cravingResult && <HabitUpgradeCard ladder={cravingResult.habit_ladder} />}

      <View style={styles.section}>
        <View style={styles.sectionHeader}>
          <Text style={styles.sectionTitle}>Browse by Category</Text>
          <Pressable onPress={() => router.push('/(tabs)/explore')}>
            <Text style={styles.clearLink}>
              All {totalCatalogCount > 0 ? totalCatalogCount : '900+'} items →
            </Text>
          </Pressable>
        </View>

        {loadingCats ? (
          <ActivityIndicator size="large" color={COLORS.emerald} style={{ marginTop: 20 }} />
        ) : catError ? (
          <View style={styles.errorCard}>
            <Ionicons name="cloud-offline" size={18} color={COLORS.coralText} />
            <Text style={styles.errorText}>
              Could not load categories: {catError}. Make sure FastAPI is running.
            </Text>
          </View>
        ) : (
          <View style={styles.categoryGrid}>
            {categories.map((cat) => {
              const badgeTheme = CATEGORY_THEMES[cat.category];
              return (
                <Pressable
                  key={cat.category}
                  onPress={() => handleCategoryPress(cat.category)}
                  style={({ pressed }) => [
                    styles.catCard,
                    badgeTheme && { borderColor: badgeTheme.border },
                    pressed && { opacity: 0.9, transform: [{ scale: 0.99 }] },
                  ]}
                >
                  <View style={styles.catTopRow}>
                    <CategoryIcon category={cat.category} size={28} />
                    {typeof cat.product_count === 'number' && cat.product_count > 0 && (
                      <View
                        style={[
                          styles.catCountPill,
                          badgeTheme && {
                            backgroundColor: badgeTheme.bg,
                            borderColor: badgeTheme.border,
                          },
                        ]}
                      >
                        <Text
                          style={[
                            styles.catCountText,
                            badgeTheme && { color: badgeTheme.primary },
                          ]}
                        >
                          {cat.product_count} items
                        </Text>
                      </View>
                    )}
                  </View>
                  <Text style={styles.catTitle} numberOfLines={2}>
                    {cat.display_name}
                  </Text>
                  <Text style={styles.catMeta}>
                    Scored per {cat.unit_basis}
                  </Text>
                </Pressable>
              );
            })}
          </View>
        )}
      </View>
    </View>
  );

  return (
    <View style={styles.screen}>
      <FlatList
        data={cravingResult?.results ?? []}
        extraData={`${cravingSort}:${cravingCategory ?? 'all'}:${cravingResult?.total_matches ?? 0}:${cravingResult?.results.length ?? 0}`}
        keyExtractor={(item) => item.product.id}
        contentContainerStyle={styles.scrollContent}
        keyboardShouldPersistTaps="handled"
        initialNumToRender={10}
        windowSize={7}
        ListHeaderComponent={headerContent}
        ListFooterComponent={footerContent}
        ItemSeparatorComponent={() => <View style={{ height: 10 }} />}
        onEndReachedThreshold={0.35}
        onEndReached={() => {
          if (
            cravingResult &&
            !cravingLoading &&
            !cravingLoadingMore &&
            cravingResult.results.length < cravingResult.total_matches
          ) {
            runCravingQuery({
              targetQuery: activeCravingQuery,
              category: cravingCategory,
              sortBy: cravingSort,
              offset: cravingResult.results.length,
              append: true,
            });
          }
        }}
        renderItem={({ item }) => (
          <ProductCard
            product={item.product}
            matchReasons={item.match_reasons}
            onPress={() => router.push(`/product/${item.product.id}`)}
          />
        )}
      />

      <CompareTrayBar />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: COLORS.background,
  },
  scrollContent: {
    padding: 16,
    paddingBottom: 32,
  },
  headerBlock: {
    gap: 16,
    marginBottom: 10,
  },
  footerBlock: {
    gap: 16,
    marginTop: 14,
  },
  resultsControls: {
    gap: 10,
  },
  sortRow: {
    flexDirection: 'row',
    gap: 8,
  },
  sortPill: {
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
    paddingHorizontal: 11,
    paddingVertical: 6,
    borderRadius: 999,
  },
  sortPillActive: {
    backgroundColor: COLORS.navy,
    borderColor: COLORS.navy,
  },
  sortPillText: {
    fontSize: 12,
    fontWeight: '700',
    color: COLORS.slate,
  },
  sortPillTextActive: {
    color: COLORS.white,
  },
  catFilterPill: {
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
    paddingHorizontal: 11,
    paddingVertical: 6,
    borderRadius: 999,
  },
  catFilterActive: {
    backgroundColor: COLORS.emeraldTint,
    borderColor: COLORS.emerald,
  },
  catFilterText: {
    fontSize: 11.5,
    fontWeight: '600',
    color: COLORS.slate,
  },
  catFilterTextActive: {
    color: COLORS.emerald,
    fontWeight: '700',
  },
  loadMoreBtn: {
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.emeraldBorder,
    borderRadius: 12,
    paddingVertical: 12,
    alignItems: 'center',
  },
  loadMoreText: {
    color: COLORS.emerald,
    fontSize: 13,
    fontWeight: '700',
  },
  heroCard: {
    backgroundColor: COLORS.surface,
    borderRadius: 20,
    padding: 18,
    borderWidth: 1,
    borderColor: COLORS.border,
    gap: 10,
    shadowColor: '#0F172A',
    shadowOffset: { width: 0, height: 3 },
    shadowOpacity: 0.05,
    shadowRadius: 10,
    elevation: 2,
  },
  brandRow: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  brandPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: COLORS.emeraldTint,
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 999,
  },
  brandPillText: {
    fontSize: 11,
    fontWeight: '800',
    color: COLORS.emerald,
    letterSpacing: 0.6,
  },
  heading: {
    fontSize: 25,
    fontWeight: '800',
    color: COLORS.navy,
    lineHeight: 31,
  },
  subheading: {
    fontSize: 14,
    color: COLORS.slate,
    lineHeight: 20,
  },
  searchBox: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: COLORS.surfaceMuted,
    borderRadius: 14,
    paddingLeft: 12,
    paddingRight: 6,
    paddingVertical: 6,
    borderWidth: 1,
    borderColor: COLORS.border,
    gap: 8,
    marginTop: 4,
  },
  input: {
    flex: 1,
    fontSize: 14,
    color: COLORS.navy,
    paddingVertical: 6,
  },
  searchBtn: {
    backgroundColor: COLORS.emerald,
    paddingHorizontal: 14,
    paddingVertical: 9,
    borderRadius: 10,
    minWidth: 62,
    alignItems: 'center',
  },
  searchBtnDisabled: {
    backgroundColor: COLORS.muted,
  },
  searchBtnText: {
    color: COLORS.white,
    fontSize: 13,
    fontWeight: '700',
  },
  typeaheadBox: {
    backgroundColor: COLORS.surface,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: COLORS.border,
    overflow: 'hidden',
  },
  typeaheadRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 10,
    paddingHorizontal: 12,
    paddingVertical: 9,
    borderBottomWidth: 1,
    borderBottomColor: COLORS.surfaceMuted,
  },
  typeaheadName: {
    fontSize: 13,
    fontWeight: '700',
    color: COLORS.navy,
  },
  typeaheadMeta: {
    fontSize: 11,
    color: COLORS.muted,
  },
  recentWrap: {
    gap: 4,
  },
  recentHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  recentLabel: {
    fontSize: 10,
    fontWeight: '800',
    color: COLORS.muted,
    letterSpacing: 0.5,
  },
  recentClear: {
    fontSize: 11,
    fontWeight: '700',
    color: COLORS.slate,
  },
  recentChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    backgroundColor: COLORS.surfaceMuted,
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: 999,
  },
  recentChipText: {
    fontSize: 12,
    fontWeight: '600',
    color: COLORS.navy,
  },
  chipsRow: {
    gap: 8,
    paddingTop: 4,
  },
  chip: {
    backgroundColor: COLORS.emeraldTint,
    borderWidth: 1,
    borderColor: COLORS.emeraldBorder,
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: 999,
  },
  chipText: {
    color: COLORS.emerald,
    fontSize: 12,
    fontWeight: '600',
  },
  shelfCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    backgroundColor: COLORS.navy,
    borderRadius: 18,
    padding: 15,
  },
  shelfIcon: {
    width: 44,
    height: 44,
    borderRadius: 14,
    backgroundColor: COLORS.emerald,
    alignItems: 'center',
    justifyContent: 'center',
  },
  shelfEyebrow: {
    fontSize: 10,
    fontWeight: '800',
    color: COLORS.emeraldLight,
    letterSpacing: 0.6,
  },
  shelfTitle: {
    fontSize: 15,
    fontWeight: '800',
    color: COLORS.white,
  },
  shelfSub: {
    fontSize: 12,
    color: '#CBD5E1',
  },
  section: {
    gap: 12,
  },
  sectionHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 8,
  },
  sectionTitle: {
    fontSize: 18,
    fontWeight: '800',
    color: COLORS.navy,
  },
  intentText: {
    fontSize: 12,
    color: COLORS.slate,
    marginTop: 2,
  },
  clearLink: {
    fontSize: 13,
    fontWeight: '700',
    color: COLORS.emerald,
  },
  listGap: {
    gap: 10,
  },
  categoryGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 10,
  },
  catCard: {
    width: '48.3%',
    backgroundColor: COLORS.surface,
    borderRadius: 18,
    padding: 14,
    borderWidth: 1,
    borderColor: COLORS.border,
    gap: 9,
    shadowColor: '#0F172A',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.04,
    shadowRadius: 6,
    elevation: 1,
  },
  catTopRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    gap: 6,
  },
  catCountPill: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 999,
    backgroundColor: COLORS.surfaceMuted,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  catCountText: {
    fontSize: 10.5,
    fontWeight: '800',
    color: COLORS.slate,
  },
  catTitle: {
    fontSize: 14.5,
    fontWeight: '800',
    color: COLORS.navy,
    lineHeight: 19,
  },
  catMeta: {
    fontSize: 11,
    color: COLORS.slate,
    fontWeight: '600',
  },
  errorCard: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: COLORS.coralBg,
    padding: 12,
    borderRadius: 12,
  },
  errorText: {
    flex: 1,
    fontSize: 13,
    color: COLORS.coralText,
    fontWeight: '600',
  },
  emptyCard: {
    backgroundColor: COLORS.surface,
    padding: 16,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  emptyText: {
    fontSize: 13,
    color: COLORS.slate,
  },
});
