import React, { useEffect, useState } from 'react';
import {
  ActivityIndicator,
  Pressable,
  SafeAreaView,
  ScrollView,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Ionicons } from '@expo/vector-icons';
import { useRankwiseState } from '../context/CompareContext';
import { COLORS } from '../theme';
import { RankWiseLogo } from './RankWiseLogo';

export const TERMS_ACCEPTED_KEY = 'rankwise_terms_accepted_v1';

interface SafetyTermsGateProps {
  children: React.ReactNode;
}

export function SafetyTermsGate({ children }: SafetyTermsGateProps) {
  const { termsModalOpen, closeTermsModal } = useRankwiseState();
  const [checking, setChecking] = useState(true);
  const [accepted, setAccepted] = useState(false);
  const [checkedBox, setCheckedBox] = useState(false);

  useEffect(() => {
    let active = true;
    AsyncStorage.getItem(TERMS_ACCEPTED_KEY)
      .then((val) => {
        if (active) {
          setAccepted(val === 'true');
        }
      })
      .catch(() => {})
      .finally(() => {
        if (active) setChecking(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleAccept = async () => {
    if (!checkedBox) return;
    try {
      await AsyncStorage.setItem(TERMS_ACCEPTED_KEY, 'true');
    } catch {
      // Proceed even if storage write is restricted
    }
    setAccepted(true);
    closeTermsModal();
  };

  if (checking) {
    return (
      <View style={styles.loadingScreen}>
        <ActivityIndicator size="large" color={COLORS.emerald} />
        <Text style={styles.loadingText}>Loading RankWise...</Text>
      </View>
    );
  }

  // Hard-blocking first-launch gate OR user-opened "Terms & Safety" review screen
  if (!accepted || termsModalOpen) {
    const isRevisit = accepted && termsModalOpen;

    return (
      <SafeAreaView style={styles.gateScreen}>
        <ScrollView contentContainerStyle={styles.scrollContent}>
          <View style={styles.headerRow}>
            <RankWiseLogo size="md" />
            {isRevisit ? (
              <Pressable onPress={closeTermsModal} style={styles.closeBtn}>
                <Ionicons name="close" size={20} color={COLORS.navy} />
              </Pressable>
            ) : (
              <View style={styles.badge}>
                <Ionicons name="shield-checkmark" size={14} color={COLORS.emerald} />
                <Text style={styles.badgeText}>SAFETY GATE</Text>
              </View>
            )}
          </View>

          <Text style={styles.title}>Before You Compare with RankWise</Text>
          <Text style={styles.subtitle}>
            Please review and acknowledge the scope, medical warnings, and liability terms of RankWise.
          </Text>

          <View style={styles.card}>
            <View style={styles.pointHeader}>
              <Ionicons name="school-outline" size={20} color={COLORS.emerald} />
              <Text style={styles.pointTitle}>1. Educational, Research &amp; Demo Purpose Only</Text>
            </View>
            <Text style={styles.pointBody}>
              RankWise is built strictly for <Text style={styles.bold}>educational, research, and informational demonstration purposes only</Text>. Label rankings reflect comparative category scoring using available data and source verification dates (curated Indian labels and Open Food Facts). Missing nutrition fields remain marked Not Listed (N/A) and are never treated as zero.
            </Text>
          </View>

          <View style={styles.card}>
            <View style={styles.pointHeader}>
              <Ionicons name="medkit-outline" size={20} color={COLORS.amberText} />
              <Text style={styles.pointTitle}>2. Medical, Allergy &amp; Religious Dietary Warning</Text>
            </View>
            <Text style={styles.pointBody}>
              Do <Text style={styles.bold}>NOT</Text> rely on RankWise to manage food allergies, intolerances, medical conditions, or religious dietary laws. Manufacturers frequently alter recipes and batch cross-contamination warnings. Users <Text style={styles.bold}>must consult a qualified physician or medical professional</Text> before purchasing, procuring, consuming, or distributing any product based on information shown in this app, and must always cross-check the physical product wrapper directly.
            </Text>
          </View>

          <View style={styles.card}>
            <View style={styles.pointHeader}>
              <Ionicons name="checkmark-done-circle-outline" size={20} color={COLORS.infoText} />
              <Text style={styles.pointTitle}>3. Zero Liability &amp; Zero Sponsorship</Text>
            </View>
            <Text style={styles.pointBody}>
              You acknowledge and agree that <Text style={styles.bold}>RankWise and its creators accept zero responsibility or liability</Text> for any miscalculated, adverse, or unintended decisions made on the basis of the app. RankWise receives zero brand sponsorships, paid placements, or promotional boosts; all rankings come strictly from our deterministic mathematical engine.
            </Text>
          </View>

          {!isRevisit ? (
            <View style={styles.ackSection}>
              <Pressable
                onPress={() => setCheckedBox((prev) => !prev)}
                style={styles.checkboxRow}
              >
                <View style={[styles.checkbox, checkedBox && styles.checkboxChecked]}>
                  {checkedBox && (
                    <Ionicons name="checkmark" size={16} color={COLORS.white} />
                  )}
                </View>
                <Text style={styles.checkboxLabel}>
                  I understand that RankWise is strictly for educational/informational demonstration only, accept zero-liability terms, will consult a physician or medical professional for dietary/medical decisions, and will always verify the physical product wrapper directly.
                </Text>
              </Pressable>

              <Pressable
                onPress={handleAccept}
                disabled={!checkedBox}
                style={[styles.agreeBtn, !checkedBox && styles.agreeBtnDisabled]}
              >
                <Text style={styles.agreeBtnText}>I Understand &amp; Agree</Text>
              </Pressable>
            </View>
          ) : (
            <Pressable onPress={closeTermsModal} style={styles.agreeBtn}>
              <Text style={styles.agreeBtnText}>Back to RankWise</Text>
            </Pressable>
          )}
        </ScrollView>
      </SafeAreaView>
    );
  }

  return <>{children}</>;
}

const styles = StyleSheet.create({
  loadingScreen: {
    flex: 1,
    backgroundColor: COLORS.background,
    alignItems: 'center',
    justifyContent: 'center',
    gap: 10,
  },
  loadingText: {
    fontSize: 13,
    color: COLORS.slate,
    fontWeight: '600',
  },
  gateScreen: {
    flex: 1,
    backgroundColor: COLORS.background,
  },
  scrollContent: {
    padding: 20,
    paddingBottom: 36,
    gap: 14,
  },
  headerRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  badge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: COLORS.emeraldTint,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 999,
  },
  badgeText: {
    fontSize: 11,
    fontWeight: '800',
    color: COLORS.emerald,
    letterSpacing: 0.5,
  },
  closeBtn: {
    width: 34,
    height: 34,
    borderRadius: 17,
    backgroundColor: COLORS.surface,
    borderWidth: 1,
    borderColor: COLORS.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
  title: {
    fontSize: 24,
    fontWeight: '800',
    color: COLORS.navy,
    lineHeight: 30,
  },
  subtitle: {
    fontSize: 14,
    color: COLORS.slate,
    lineHeight: 20,
  },
  card: {
    backgroundColor: COLORS.surface,
    borderRadius: 16,
    padding: 16,
    borderWidth: 1,
    borderColor: COLORS.border,
    gap: 8,
  },
  pointHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  pointTitle: {
    fontSize: 15,
    fontWeight: '800',
    color: COLORS.navy,
    flex: 1,
  },
  pointBody: {
    fontSize: 13.5,
    color: COLORS.slate,
    lineHeight: 20,
  },
  bold: {
    fontWeight: '800',
    color: COLORS.navy,
  },
  ackSection: {
    gap: 14,
    marginTop: 4,
  },
  checkboxRow: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 10,
    backgroundColor: COLORS.surface,
    padding: 14,
    borderRadius: 14,
    borderWidth: 1,
    borderColor: COLORS.border,
  },
  checkbox: {
    width: 22,
    height: 22,
    borderRadius: 6,
    borderWidth: 2,
    borderColor: COLORS.emerald,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 2,
  },
  checkboxChecked: {
    backgroundColor: COLORS.emerald,
  },
  checkboxLabel: {
    flex: 1,
    fontSize: 13,
    fontWeight: '600',
    color: COLORS.navy,
    lineHeight: 19,
  },
  agreeBtn: {
    backgroundColor: COLORS.emerald,
    paddingVertical: 15,
    borderRadius: 14,
    alignItems: 'center',
  },
  agreeBtnDisabled: {
    backgroundColor: COLORS.muted,
  },
  agreeBtnText: {
    color: COLORS.white,
    fontSize: 15,
    fontWeight: '800',
  },
});
