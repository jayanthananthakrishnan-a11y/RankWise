import React, { useEffect, useRef } from 'react';
import {
  Animated,
  Modal,
  Pressable,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useRouter } from 'expo-router';
import { useRankwiseState } from '../context/CompareContext';
import { COLORS } from '../theme';
import { RankWiseLogo } from './RankWiseLogo';

const DRAWER_WIDTH = 304;

export function AppDrawer() {
  const router = useRouter();
  const { drawerOpen, closeDrawer, openTermsModal, compareItems } = useRankwiseState();
  const slideAnim = useRef(new Animated.Value(-DRAWER_WIDTH)).current;

  useEffect(() => {
    if (drawerOpen) {
      slideAnim.setValue(-DRAWER_WIDTH);
      Animated.timing(slideAnim, {
        toValue: 0,
        duration: 210,
        useNativeDriver: true,
      }).start();
    }
  }, [drawerOpen, slideAnim]);

  const handleClose = () => {
    Animated.timing(slideAnim, {
      toValue: -DRAWER_WIDTH,
      duration: 160,
      useNativeDriver: true,
    }).start(() => closeDrawer());
  };

  const navigateTo = (href: '/(tabs)' | '/(tabs)/explore' | '/(tabs)/compare' | '/shelf-compare') => {
    handleClose();
    router.push(href);
  };

  const handleOpenTerms = () => {
    handleClose();
    setTimeout(() => {
      openTermsModal();
    }, 180);
  };

  return (
    <Modal
      visible={drawerOpen}
      transparent
      animationType="fade"
      onRequestClose={handleClose}
      statusBarTranslucent
    >
      <View style={styles.backdropWrap}>
        <Pressable style={styles.backdrop} onPress={handleClose} />

        <Animated.View
          style={[
            styles.drawerPanel,
            { transform: [{ translateX: slideAnim }] },
          ]}
        >
          <SafeAreaView style={styles.safeInner}>
            {/* Drawer Header */}
            <View style={styles.drawerHeader}>
              <RankWiseLogo size="md" subtitle="Smarter Packaged Food Swaps" />
              <Pressable onPress={handleClose} style={styles.closeBtn} hitSlop={10}>
                <Ionicons name="close" size={20} color={COLORS.navy} />
              </Pressable>
            </View>

            <ScrollView contentContainerStyle={styles.navList}>
              <Text style={styles.navSectionLabel}>NAVIGATE</Text>

              <Pressable
                onPress={() => navigateTo('/(tabs)')}
                style={({ pressed }) => [styles.navItem, pressed && styles.navItemPressed]}
              >
                <View style={styles.navIconWrap}>
                  <Ionicons name="home-outline" size={19} color={COLORS.emerald} />
                </View>
                <View style={styles.navTextWrap}>
                  <Text style={styles.navTitle}>Home</Text>
                  <Text style={styles.navSub}>Craving search &amp; 8 Indian categories</Text>
                </View>
              </Pressable>

              <Pressable
                onPress={() => navigateTo('/(tabs)/explore')}
                style={({ pressed }) => [styles.navItem, pressed && styles.navItemPressed]}
              >
                <View style={styles.navIconWrap}>
                  <Ionicons name="search-outline" size={19} color={COLORS.emerald} />
                </View>
                <View style={styles.navTextWrap}>
                  <Text style={styles.navTitle}>Explore</Text>
                  <Text style={styles.navSub}>Filter &amp; sort 700+ packaged foods</Text>
                </View>
              </Pressable>

              <Pressable
                onPress={() => navigateTo('/(tabs)/compare')}
                style={({ pressed }) => [styles.navItem, pressed && styles.navItemPressed]}
              >
                <View style={styles.navIconWrap}>
                  <Ionicons name="git-compare-outline" size={19} color={COLORS.emerald} />
                </View>
                <View style={styles.navTextWrap}>
                  <Text style={styles.navTitle}>Compare</Text>
                  <Text style={styles.navSub}>Side-by-side nutrition breakdown</Text>
                </View>
                {compareItems.length > 0 && (
                  <View style={styles.countPill}>
                    <Text style={styles.countPillText}>{compareItems.length}</Text>
                  </View>
                )}
              </Pressable>

              <Pressable
                onPress={() => navigateTo('/shelf-compare')}
                style={({ pressed }) => [styles.navItemHighlight, pressed && styles.navItemPressed]}
              >
                <View style={styles.navIconHighlight}>
                  <Ionicons name="storefront-outline" size={19} color={COLORS.white} />
                </View>
                <View style={styles.navTextWrap}>
                  <Text style={styles.navTitle}>At a Shop? Shelf Compare</Text>
                  <Text style={styles.navSub}>Rank 2–6 packets in front of you</Text>
                </View>
                <Ionicons name="chevron-forward" size={16} color={COLORS.emerald} />
              </Pressable>

              <View style={styles.divider} />
              <Text style={styles.navSectionLabel}>TRANSPARENCY &amp; SAFETY</Text>

              <Pressable
                onPress={handleOpenTerms}
                style={({ pressed }) => [styles.navItem, pressed && styles.navItemPressed]}
              >
                <View style={[styles.navIconWrap, { backgroundColor: COLORS.amberBg }]}>
                  <Ionicons name="shield-checkmark-outline" size={19} color={COLORS.amberText} />
                </View>
                <View style={styles.navTextWrap}>
                  <Text style={styles.navTitle}>Terms, Safety &amp; Disclaimer</Text>
                  <Text style={styles.navSub}>Medical disclaimer, zero-sponsorship policy</Text>
                </View>
              </Pressable>
            </ScrollView>

            {/* Pinned High-Visibility Safety Reminder */}
            <View style={styles.safetyBox}>
              <View style={styles.safetyHeader}>
                <Ionicons name="warning" size={16} color={COLORS.amberText} />
                <Text style={styles.safetyTitle}>IMPORTANT SAFETY REMINDER</Text>
              </View>
              <Text style={styles.safetyBody}>
                RankWise is strictly for educational, research, and informational demonstration purposes only. It is NOT a substitute for a qualified physician, allergist, or registered dietitian. Consult a medical professional before acting on any label insights and always check the physical wrapper.
              </Text>
            </View>
          </SafeAreaView>
        </Animated.View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  backdropWrap: {
    flex: 1,
    flexDirection: 'row',
  },
  backdrop: {
    position: 'absolute',
    top: 0,
    right: 0,
    bottom: 0,
    left: 0,
    backgroundColor: 'rgba(15, 23, 42, 0.48)',
  },
  drawerPanel: {
    width: DRAWER_WIDTH,
    maxWidth: '86%',
    height: '100%',
    backgroundColor: COLORS.surface,
    borderRightWidth: 1,
    borderRightColor: COLORS.border,
    shadowColor: '#0F172A',
    shadowOffset: { width: 6, height: 0 },
    shadowOpacity: 0.16,
    shadowRadius: 16,
    elevation: 14,
  },
  safeInner: {
    flex: 1,
    justifyContent: 'space-between',
  },
  drawerHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingTop: 18,
    paddingBottom: 14,
    borderBottomWidth: 1,
    borderBottomColor: COLORS.border,
    backgroundColor: COLORS.background,
  },
  closeBtn: {
    width: 32,
    height: 32,
    borderRadius: 16,
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
  navList: {
    padding: 14,
    gap: 6,
  },
  navSectionLabel: {
    fontSize: 10.5,
    fontWeight: '800',
    color: COLORS.muted,
    letterSpacing: 0.7,
    paddingHorizontal: 6,
    marginTop: 4,
    marginBottom: 4,
  },
  navItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 11,
    paddingHorizontal: 10,
    paddingVertical: 10,
    borderRadius: 12,
  },
  navItemHighlight: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 11,
    paddingHorizontal: 10,
    paddingVertical: 11,
    borderRadius: 12,
    backgroundColor: COLORS.emeraldTint,
    borderWidth: 1,
    borderColor: COLORS.emeraldBorder,
    marginTop: 2,
  },
  navItemPressed: {
    backgroundColor: COLORS.surfaceMuted,
  },
  navIconWrap: {
    width: 34,
    height: 34,
    borderRadius: 10,
    backgroundColor: COLORS.emeraldTint,
    alignItems: 'center',
    justifyContent: 'center',
  },
  navIconHighlight: {
    width: 34,
    height: 34,
    borderRadius: 10,
    backgroundColor: COLORS.emerald,
    alignItems: 'center',
    justifyContent: 'center',
  },
  navTextWrap: {
    flex: 1,
    gap: 1,
  },
  navTitle: {
    fontSize: 14,
    fontWeight: '700',
    color: COLORS.navy,
  },
  navSub: {
    fontSize: 11,
    color: COLORS.slate,
  },
  countPill: {
    minWidth: 22,
    height: 22,
    paddingHorizontal: 6,
    borderRadius: 11,
    backgroundColor: COLORS.emerald,
    alignItems: 'center',
    justifyContent: 'center',
  },
  countPillText: {
    fontSize: 11,
    fontWeight: '800',
    color: COLORS.white,
  },
  divider: {
    height: 1,
    backgroundColor: COLORS.border,
    marginVertical: 8,
  },
  safetyBox: {
    margin: 14,
    marginTop: 6,
    backgroundColor: COLORS.amberBg,
    borderWidth: 1,
    borderColor: '#FDE68A',
    borderRadius: 14,
    padding: 12,
    gap: 5,
  },
  safetyHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  safetyTitle: {
    fontSize: 10.5,
    fontWeight: '800',
    color: COLORS.amberText,
    letterSpacing: 0.4,
  },
  safetyBody: {
    fontSize: 11,
    lineHeight: 16,
    color: '#78350F',
    fontWeight: '500',
  },
});
