import React from 'react';
import { Pressable, StyleSheet, Text } from 'react-native';
import { Tabs } from 'expo-router';
import { Ionicons } from '@expo/vector-icons';
import { RankWiseLogo } from '../../src/components/RankWiseLogo';
import { useRankwiseState } from '../../src/context/CompareContext';
import { COLORS } from '../../src/theme';

function HamburgerButton() {
  const { openDrawer } = useRankwiseState();
  return (
    <Pressable
      onPress={openDrawer}
      style={styles.menuBtn}
      hitSlop={10}
      accessibilityLabel="Open navigation menu"
    >
      <Ionicons name="menu" size={24} color={COLORS.navy} />
    </Pressable>
  );
}

function TermsHeaderLink() {
  const { openTermsModal } = useRankwiseState();
  return (
    <Pressable onPress={openTermsModal} style={styles.termsBtn} hitSlop={8}>
      <Ionicons name="shield-checkmark-outline" size={14} color={COLORS.emerald} />
      <Text style={styles.termsText}>Terms &amp; Safety</Text>
    </Pressable>
  );
}

export default function TabLayout() {
  const { compareItems } = useRankwiseState();

  return (
    <Tabs
      screenOptions={{
        tabBarActiveTintColor: COLORS.emerald,
        tabBarInactiveTintColor: COLORS.muted,
        tabBarStyle: {
          backgroundColor: COLORS.surface,
          borderTopColor: COLORS.border,
          height: 62,
          paddingBottom: 8,
          paddingTop: 6,
        },
        tabBarLabelStyle: {
          fontSize: 11,
          fontWeight: '700',
        },
        headerStyle: {
          backgroundColor: COLORS.surface,
        },
        headerTitleStyle: {
          color: COLORS.navy,
          fontWeight: '800',
          fontSize: 18,
        },
        headerLeft: () => <HamburgerButton />,
        headerRight: () => <TermsHeaderLink />,
      }}
    >
      <Tabs.Screen
        name="index"
        options={{
          title: 'RankWise',
          headerTitle: () => <RankWiseLogo size="sm" />,
          tabBarLabel: 'Home',
          tabBarIcon: ({ color, size }) => (
            <Ionicons name="sparkles-outline" size={size} color={String(color)} />
          ),
        }}
      />
      <Tabs.Screen
        name="explore"
        options={{
          title: 'Explore Catalog',
          tabBarLabel: 'Explore',
          tabBarIcon: ({ color, size }) => (
            <Ionicons name="search-outline" size={size} color={String(color)} />
          ),
        }}
      />
      <Tabs.Screen
        name="compare"
        options={{
          title: 'Compare Products',
          tabBarLabel: 'Compare',
          tabBarBadge: compareItems.length > 0 ? compareItems.length : undefined,
          tabBarBadgeStyle: {
            backgroundColor: COLORS.emerald,
            color: COLORS.white,
            fontSize: 10,
            fontWeight: '800',
          },
          tabBarIcon: ({ color, size }) => (
            <Ionicons name="git-compare-outline" size={size} color={String(color)} />
          ),
        }}
      />
    </Tabs>
  );
}

const styles = StyleSheet.create({
  menuBtn: {
    marginLeft: 14,
    padding: 4,
    borderRadius: 8,
  },
  termsBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    marginRight: 14,
    paddingHorizontal: 9,
    paddingVertical: 5,
    borderRadius: 999,
    backgroundColor: COLORS.emeraldTint,
    borderWidth: 1,
    borderColor: COLORS.emeraldBorder,
  },
  termsText: {
    fontSize: 11.5,
    fontWeight: '700',
    color: COLORS.emerald,
  },
});
