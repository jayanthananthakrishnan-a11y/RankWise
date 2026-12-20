import React, { useCallback, useEffect, useState } from 'react';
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
  type CategoryMetadata,
  type ProductSummary,
  rankwiseApi,
} from '../../src/api/client';
import { CompareTrayBar } from '../../src/components/CompareTrayBar';
import { ProductCard } from '../../src/components/ProductCard';
import { ScoreBadge } from '../../src/components/ScoreBadge';
import { useRankwiseState } from '../../src/context/CompareContext';
import { COLORS, formatCategoryLabel } from '../../src/theme';

type SortMode = 'score_desc' | 'score_asc' | 'name_asc';

export default function ExploreScreen() {
  const router = useRouter();
  const { exploreCategory, setExploreCategory, recentSearches, recordSearch } =
    useRankwiseState();

  const [categories, setCategories] = useState<CategoryMetadata[]>([]);
  const [searchInput, setSearchInput] = useState('');
  const [searchFocused, setSearchFocused] = useState(false);
  const [typeahead, setTypeahead] = useState<ProductSummary[]>([]);
  const [activeQuery, setActiveQuery] = useState('');
  const [sortBy, setSortBy] = useState<SortMode>('score_desc');

  const [products, setProducts] = useState<ProductSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    rankwiseApi
      .getCategories()
      .then(setCategories)
      .catch(() => {});
  }, []);

  const fetchProducts = useCallback(
    async (offset = 0, append = false) => {
      if (append) setLoadingMore(true);
      else setLoading(true);
      setError(null);

      try {
        const res = await rankwiseApi.getProducts({
          category: exploreCategory || undefined,
          market: 'IN',
          q: activeQuery || undefined,
          sort_by: sortBy,
          limit: 25,
          offset,
        });
        setTotal(res.total);
        setProducts((prev) => (append ? [...prev, ...res.items] : res.items));
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load products.');
      } finally {
        setLoading(false);
        setLoadingMore(false);
      }
    },
    [exploreCategory, activeQuery, sortBy]
  );

  useEffect(() => {
    fetchProducts(0, false);
  }, [fetchProducts]);

  useEffect(() => {
    const trimmed = searchInput.trim();
    if (!searchFocused || trimmed.length < 2) {
      setTypeahead([]);
      return;
    }
    const timer = setTimeout(() => {
      rankwiseApi
        .getProducts({
          q: trimmed,
          category: exploreCategory || undefined,
          market: 'IN',
          limit: 5,
        })
        .then((res) => setTypeahead(res.items))
        .catch(() => setTypeahead([]));
    }, 220);
    return () => clearTimeout(timer);
  }, [searchInput, searchFocused, exploreCategory]);

  const submitSearch = (override?: string) => {
    const q = (override ?? searchInput).trim();
    if (override !== undefined) setSearchInput(override);
    setActiveQuery(q);
    setSearchFocused(false);
    setTypeahead([]);
    if (q.length >= 2) recordSearch(q);
  };

  return (
    <View style={styles.screen}>
      <View style={styles.controlsWrap}>
        <View style={styles.searchRow}>
          <View style={styles.searchBox}>
            <Ionicons name="search" size={17} color={COLORS.muted} />
            <TextInput
              value={searchInput}
              onFocus={() => setSearchFocused(true)}
              onChangeText={setSearchInput}
              placeholder="Search brand, product, or ingredient..."
              placeholderTextColor={COLORS.muted}
              style={styles.input}
              returnKeyType="search"
              onSubmitEditing={() => submitSearch()}
            />
            {searchInput.length > 0 && (
              <Pressable
                onPress={() => {
                  setSearchInput('');
                  setActiveQuery('');
                  setTypeahead([]);
                }}
                hitSlop={8}
              >
                <Ionicons name="close-circle" size={18} color={COLORS.muted} />
              </Pressable>
            )}
          </View>
          <Pressable
            onPress={() => submitSearch()}
            style={styles.goBtn}
          >
            <Text style={styles.goBtnText}>Go</Text>
          </Pressable>
        </View>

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

        {recentSearches.length > 0 && searchInput.trim().length === 0 && (
          <ScrollView
            horizontal
            showsHorizontalScrollIndicator={false}
            contentContainerStyle={styles.filterRow}
          >
            {recentSearches.map((term) => (
              <Pressable
                key={term}
                onPress={() => submitSearch(term)}
                style={styles.recentPill}
              >
                <Ionicons name="time-outline" size={12} color={COLORS.slate} />
                <Text style={styles.recentText}>{term}</Text>
              </Pressable>
            ))}
          </ScrollView>
        )}

        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.filterRow}
        >
          <Pressable
            onPress={() => setExploreCategory(null)}
            style={[
              styles.filterPill,
              exploreCategory === null && styles.filterPillActive,
            ]}
          >
            <Text
              style={[
                styles.filterText,
                exploreCategory === null && styles.filterTextActive,
              ]}
            >
              All Categories
            </Text>
          </Pressable>
          {categories.map((cat) => {
            const active = exploreCategory === cat.category;
            return (
              <Pressable
                key={cat.category}
                onPress={() => setExploreCategory(active ? null : cat.category)}
                style={[styles.filterPill, active && styles.filterPillActive]}
              >
                <Text style={[styles.filterText, active && styles.filterTextActive]}>
                  {cat.display_name}
                </Text>
              </Pressable>
            );
          })}
        </ScrollView>

        <View style={styles.statusRow}>
          <Text style={styles.countText}>
            {total} {total === 1 ? 'product' : 'products'} in India
          </Text>
          <View style={styles.sortGroup}>
            {(
              [
                { key: 'score_desc', label: 'Best First' },
                { key: 'score_asc', label: 'Lowest First' },
                { key: 'name_asc', label: 'A–Z' },
              ] as const
            ).map((opt) => {
              const active = sortBy === opt.key;
              return (
                <Pressable
                  key={opt.key}
                  onPress={() => setSortBy(opt.key)}
                  style={[styles.sortChip, active && styles.sortChipActive]}
                >
                  <Text style={[styles.sortChipText, active && styles.sortChipTextActive]}>
                    {opt.label}
                  </Text>
                </Pressable>
              );
            })}
          </View>
        </View>
      </View>

      {loading ? (
        <View style={styles.center}>
          <ActivityIndicator size="large" color={COLORS.emerald} />
        </View>
      ) : error ? (
        <View style={styles.center}>
          <Text style={styles.errorText}>{error}</Text>
        </View>
      ) : (
        <FlatList
          data={products}
          keyExtractor={(item) => item.id}
          contentContainerStyle={styles.listContent}
          initialNumToRender={12}
          windowSize={7}
          ItemSeparatorComponent={() => <View style={{ height: 10 }} />}
          onEndReachedThreshold={0.35}
          onEndReached={() => {
            if (!loading && !loadingMore && products.length < total) {
              fetchProducts(products.length, true);
            }
          }}
          renderItem={({ item }) => (
            <ProductCard
              product={item}
              onPress={() => router.push(`/product/${item.id}`)}
            />
          )}
          ListEmptyComponent={
            <View style={styles.emptyWrap}>
              <Text style={styles.emptyText}>
                No products matched your filters. Try clearing your search or choosing another category.
              </Text>
            </View>
          }
          ListFooterComponent={
            products.length < total ? (
              <Pressable
                onPress={() => fetchProducts(products.length, true)}
                disabled={loadingMore}
                style={styles.loadMoreBtn}
              >
                {loadingMore ? (
                  <ActivityIndicator size="small" color={COLORS.emerald} />
                ) : (
                  <Text style={styles.loadMoreText}>
                    Load more ({products.length} of {total})
                  </Text>
                )}
              </Pressable>
            ) : undefined
          }
        />
      )}

      <CompareTrayBar />
    </View>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: COLORS.background,
  },
  controlsWrap: {
    backgroundColor: COLORS.surface,
    paddingHorizontal: 14,
    paddingTop: 12,
    paddingBottom: 10,
    borderBottomWidth: 1,
    borderBottomColor: COLORS.border,
    gap: 10,
  },
  searchRow: {
    flexDirection: 'row',
    gap: 8,
    alignItems: 'center',
  },
  searchBox: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: COLORS.surfaceMuted,
    borderRadius: 12,
    paddingHorizontal: 10,
    paddingVertical: 8,
    borderWidth: 1,
    borderColor: COLORS.border,
    gap: 8,
  },
  input: {
    flex: 1,
    fontSize: 14,
    color: COLORS.navy,
  },
  goBtn: {
    backgroundColor: COLORS.emerald,
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 12,
  },
  goBtnText: {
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
    paddingVertical: 8,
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
  recentPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 999,
    backgroundColor: COLORS.surfaceMuted,
  },
  recentText: {
    fontSize: 11.5,
    fontWeight: '600',
    color: COLORS.navy,
  },
  filterRow: {
    gap: 8,
  },
  filterPill: {
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: 999,
    backgroundColor: COLORS.surfaceMuted,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  filterPillActive: {
    backgroundColor: COLORS.emerald,
    borderColor: COLORS.emerald,
  },
  filterText: {
    fontSize: 12,
    fontWeight: '600',
    color: COLORS.slate,
  },
  filterTextActive: {
    color: COLORS.white,
  },
  statusRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    flexWrap: 'wrap',
    gap: 8,
  },
  countText: {
    fontSize: 12,
    fontWeight: '600',
    color: COLORS.muted,
  },
  sortGroup: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  sortChip: {
    backgroundColor: COLORS.surfaceMuted,
    paddingHorizontal: 9,
    paddingVertical: 5,
    borderRadius: 999,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  sortChipActive: {
    backgroundColor: COLORS.navy,
    borderColor: COLORS.navy,
  },
  sortChipText: {
    fontSize: 11,
    fontWeight: '700',
    color: COLORS.slate,
  },
  sortChipTextActive: {
    color: COLORS.white,
  },
  listContent: {
    padding: 14,
    paddingBottom: 28,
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
    textAlign: 'center',
  },
  emptyWrap: {
    padding: 24,
    alignItems: 'center',
  },
  emptyText: {
    color: COLORS.slate,
    fontSize: 14,
    textAlign: 'center',
  },
  loadMoreBtn: {
    marginTop: 14,
    paddingVertical: 12,
    borderRadius: 12,
    borderWidth: 1,
    borderColor: COLORS.emeraldBorder,
    backgroundColor: COLORS.emeraldTint,
    alignItems: 'center',
  },
  loadMoreText: {
    color: COLORS.emerald,
    fontSize: 13,
    fontWeight: '700',
  },
});
