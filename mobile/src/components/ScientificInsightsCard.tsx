import React from 'react';
import { Linking, Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import type { ScientificInsight } from '../api/client';
import { COLORS } from '../theme';

interface ScientificInsightsCardProps {
  insights: ScientificInsight[];
  disclaimer?: string;
}

export function ScientificInsightsCard({
  insights,
  disclaimer,
}: ScientificInsightsCardProps) {
  if (!insights || insights.length === 0) {
    return null;
  }

  return (
    <View style={styles.card}>
      <View style={styles.header}>
        <Ionicons name="shield-checkmark" size={18} color={COLORS.emerald} />
        <Text style={styles.title}>Scientific Nutrition Context</Text>
      </View>

      <View style={styles.list}>
        {insights.map((ins) => (
          <View key={ins.topic_tag} style={styles.item}>
            <View style={styles.itemTop}>
              <View style={styles.orgBadge}>
                <Text style={styles.orgText}>{ins.source_org}</Text>
              </View>
              {ins.source_url && (
                <Pressable
                  onPress={() => {
                    if (ins.source_url) {
                      Linking.openURL(ins.source_url).catch(() => {});
                    }
                  }}
                  style={styles.linkBtn}
                  hitSlop={6}
                >
                  <Text style={styles.linkText}>Source</Text>
                  <Ionicons name="open-outline" size={12} color={COLORS.emerald} />
                </Pressable>
              )}
            </View>
            <Text style={styles.itemTitle}>{ins.title}</Text>
            <Text style={styles.itemSummary}>{ins.summary}</Text>
            <Text style={styles.docTitle} numberOfLines={1}>
              Ref: {ins.document_title}
            </Text>
          </View>
        ))}
      </View>

      <Text style={styles.disclaimer}>
        {disclaimer ||
          'RankWise provides comparative nutritional decision support based on FSSAI, ICMR-NIN, and WHO guidelines, not medical or clinical dietary advice.'}
      </Text>
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    backgroundColor: COLORS.surface,
    borderRadius: 16,
    padding: 15,
    borderWidth: 1,
    borderColor: COLORS.border,
    gap: 10,
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  title: {
    fontSize: 15,
    fontWeight: '800',
    color: COLORS.navy,
  },
  list: {
    gap: 10,
  },
  item: {
    backgroundColor: COLORS.background,
    borderRadius: 12,
    padding: 12,
    borderWidth: 1,
    borderColor: COLORS.border,
    gap: 5,
  },
  itemTop: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  orgBadge: {
    backgroundColor: COLORS.emeraldTint,
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 6,
  },
  orgText: {
    fontSize: 11,
    fontWeight: '800',
    color: COLORS.emerald,
  },
  linkBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 3,
  },
  linkText: {
    fontSize: 11.5,
    fontWeight: '700',
    color: COLORS.emerald,
  },
  itemTitle: {
    fontSize: 13.5,
    fontWeight: '800',
    color: COLORS.navy,
  },
  itemSummary: {
    fontSize: 12.5,
    color: COLORS.slate,
    lineHeight: 18,
  },
  docTitle: {
    fontSize: 11,
    color: COLORS.muted,
    fontStyle: 'italic',
  },
  disclaimer: {
    fontSize: 11,
    color: COLORS.muted,
    lineHeight: 16,
    borderTopWidth: 1,
    borderTopColor: COLORS.surfaceMuted,
    paddingTop: 8,
  },
});
