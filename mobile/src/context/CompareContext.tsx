import React, { createContext, useContext, useEffect, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import type { ProductSummary } from '../api/client';

const RECENT_SEARCHES_KEY = 'rankwise_recent_searches_v1';

interface RankwiseState {
  compareItems: ProductSummary[];
  addToCompare: (item: ProductSummary) => { added: boolean; reason?: string };
  removeFromCompare: (productId: string) => void;
  toggleCompare: (item: ProductSummary) => void;
  clearCompare: () => void;
  isInCompare: (productId: string) => boolean;

  exploreCategory: string | null;
  setExploreCategory: (category: string | null) => void;

  recentSearches: string[];
  recordSearch: (term: string) => void;
  clearRecentSearches: () => void;

  termsModalOpen: boolean;
  openTermsModal: () => void;
  closeTermsModal: () => void;

  drawerOpen: boolean;
  openDrawer: () => void;
  closeDrawer: () => void;
}

const RankwiseContext = createContext<RankwiseState | null>(null);

export function CompareProvider({ children }: { children: React.ReactNode }) {
  const [compareItems, setCompareItems] = useState<ProductSummary[]>([]);
  const [exploreCategory, setExploreCategory] = useState<string | null>(null);
  const [recentSearches, setRecentSearches] = useState<string[]>([]);
  const [termsModalOpen, setTermsModalOpen] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);

  useEffect(() => {
    AsyncStorage.getItem(RECENT_SEARCHES_KEY)
      .then((raw) => {
        if (raw) {
          const parsed = JSON.parse(raw);
          if (Array.isArray(parsed)) {
            setRecentSearches(parsed.filter((s) => typeof s === 'string').slice(0, 6));
          }
        }
      })
      .catch(() => {});
  }, []);

  const recordSearch = (term: string) => {
    const clean = term.trim();
    if (clean.length < 2) return;
    setRecentSearches((prev) => {
      const next = [
        clean,
        ...prev.filter((item) => item.toLowerCase() !== clean.toLowerCase()),
      ].slice(0, 6);
      AsyncStorage.setItem(RECENT_SEARCHES_KEY, JSON.stringify(next)).catch(() => {});
      return next;
    });
  };

  const clearRecentSearches = () => {
    setRecentSearches([]);
    AsyncStorage.removeItem(RECENT_SEARCHES_KEY).catch(() => {});
  };

  const isInCompare = (productId: string) =>
    compareItems.some((item) => item.id === productId);

  const addToCompare = (item: ProductSummary): { added: boolean; reason?: string } => {
    if (isInCompare(item.id)) {
      return { added: false, reason: 'Already in compare tray.' };
    }
    if (compareItems.length >= 4) {
      return { added: false, reason: 'Compare tray holds up to 4 products.' };
    }
    setCompareItems((prev) => [...prev, item]);
    return { added: true };
  };

  const removeFromCompare = (productId: string) => {
    setCompareItems((prev) => prev.filter((item) => item.id !== productId));
  };

  const toggleCompare = (item: ProductSummary) => {
    if (isInCompare(item.id)) {
      removeFromCompare(item.id);
    } else if (compareItems.length < 4) {
      setCompareItems((prev) => [...prev, item]);
    }
  };

  const clearCompare = () => setCompareItems([]);

  return (
    <RankwiseContext.Provider
      value={{
        compareItems,
        addToCompare,
        removeFromCompare,
        toggleCompare,
        clearCompare,
        isInCompare,
        exploreCategory,
        setExploreCategory,
        recentSearches,
        recordSearch,
        clearRecentSearches,
        termsModalOpen,
        openTermsModal: () => setTermsModalOpen(true),
        closeTermsModal: () => setTermsModalOpen(false),
        drawerOpen,
        openDrawer: () => setDrawerOpen(true),
        closeDrawer: () => setDrawerOpen(false),
      }}
    >
      {children}
    </RankwiseContext.Provider>
  );
}

export function useRankwiseState(): RankwiseState {
  const ctx = useContext(RankwiseContext);
  if (!ctx) {
    throw new Error('useRankwiseState must be used inside CompareProvider');
  }
  return ctx;
}
