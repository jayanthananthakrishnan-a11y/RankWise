import React from 'react';
import { Linking, Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { COLORS } from '../theme';

interface WhereToBuySectionProps {
  brand: string;
  productName: string;
  heading?: string;
}

const STORES = [
  {
    name: 'Blinkit',
    bg: '#FEF9C3',
    text: '#854D0E',
    buildUrl: (q: string) => `https://blinkit.com/s/?q=${encodeURIComponent(q)}`,
  },
  {
    name: 'Swiggy Instamart',
    bg: '#FFEDD5',
    text: '#9A3412',
    buildUrl: (q: string) =>
      `https://www.swiggy.com/instamart/search?query=${encodeURIComponent(q)}`,
  },
  {
    name: 'Zepto',
    bg: '#F3E8FF',
    text: '#6B21A8',
    buildUrl: (q: string) => `https://www.zeptonow.com/search?query=${encodeURIComponent(q)}`,
  },
  {
    name: 'BigBasket',
    bg: '#ECFDF5',
    text: '#065F46',
    buildUrl: (q: string) => `https://www.bigbasket.com/ps/?q=${encodeURIComponent(q)}`,
  },
] as const;

export function WhereToBuySection({
  brand,
  productName,
  heading = 'Where to Buy',
}: WhereToBuySectionProps) {
  const searchQuery = `${brand} ${productName}`.trim();

  const openUrl = (url: string) => {
    Linking.openURL(url).catch(() => {});
  };

  return (
    <View style={styles.card}>
      <View style={styles.header}>
        <Ionicons name="bag-handle-outline" size={18} color={COLORS.emerald} />
        <View style={{ flex: 1 }}>
          <Text style={styles.title}>{heading}</Text>
          <Text style={styles.subtitle} numberOfLines={1}>
            Search &ldquo;{searchQuery}&rdquo; on Indian quick-commerce &amp; grocery apps
          </Text>
        </View>
      </View>

      <View style={styles.grid}>
        {STORES.map((store) => (
          <Pressable
            key={store.name}
            onPress={() => openUrl(store.buildUrl(searchQuery))}
            style={({ pressed }) => [
              styles.storeBtn,
              { backgroundColor: store.bg },
              pressed && { opacity: 0.82 },
            ]}
          >
            <Text style={[styles.storeText, { color: store.text }]}>{store.name}</Text>
            <Ionicons name="open-outline" size={14} color={store.text} />
          </Pressable>
        ))}
      </View>

      <Pressable
        onPress={() =>
          openUrl(
            'https://www.google.com/maps/search/?api=1&query=supermarket+grocery+store+near+me'
          )
        }
        style={({ pressed }) => [styles.mapsBtn, pressed && { opacity: 0.88 }]}
      >
        <Ionicons name="location" size={16} color={COLORS.white} />
        <Text style={styles.mapsBtnText}>Find Nearby Stores (Google Maps)</Text>
      </Pressable>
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
  subtitle: {
    fontSize: 12,
    color: COLORS.muted,
    marginTop: 1,
  },
  grid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  storeBtn: {
    width: '48.5%',
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 12,
    paddingVertical: 10,
    borderRadius: 12,
  },
  storeText: {
    fontSize: 13,
    fontWeight: '800',
  },
  mapsBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    backgroundColor: COLORS.navy,
    paddingVertical: 11,
    borderRadius: 12,
    marginTop: 2,
  },
  mapsBtnText: {
    color: COLORS.white,
    fontSize: 13,
    fontWeight: '700',
  },
});
