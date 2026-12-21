import React, { useEffect, useState } from 'react';
import { StyleSheet, View } from 'react-native';
import { Image } from 'expo-image';
import { Ionicons } from '@expo/vector-icons';
import { CATEGORY_ICONS, COLORS } from '../theme';

interface ProductImageProps {
  imageUrl: string | null | undefined;
  category: string;
  size?: number;
  borderRadius?: number;
}

function normalizeImageUri(url: string | null | undefined): string | null {
  if (!url) return null;
  const trimmed = url.trim();
  if (!trimmed) return null;
  return trimmed.startsWith('http://') ? `https://${trimmed.slice(7)}` : trimmed;
}

export function ProductImage({
  imageUrl,
  category,
  size = 64,
  borderRadius = 14,
}: ProductImageProps) {
  const safeUri = normalizeImageUri(imageUrl);
  const [failed, setFailed] = useState(false);
  const [loaded, setLoaded] = useState(false);

  // Reset states when FlatList recycles this card for a new product URL
  useEffect(() => {
    setFailed(false);
    setLoaded(false);
  }, [safeUri]);

  const catStyle = CATEGORY_ICONS[category] || {
    icon: 'fast-food',
    tint: COLORS.emerald,
    bg: COLORS.emeraldTint,
  };

  const fallbackLayer = (
    <View
      style={[
        styles.fallback,
        {
          width: size,
          height: size,
          borderRadius,
          backgroundColor: catStyle.bg,
        },
      ]}
    >
      <Ionicons
        name={catStyle.icon as keyof typeof Ionicons.glyphMap}
        size={Math.round(size * 0.44)}
        color={catStyle.tint}
      />
    </View>
  );

  if (safeUri && !failed) {
    return (
      <View
        style={[
          styles.imageContainer,
          { width: size, height: size, borderRadius, backgroundColor: catStyle.bg },
        ]}
      >
        {/* Crisp category placeholder stays visible underneath until remote image loads */}
        <View style={StyleSheet.absoluteFill}>{fallbackLayer}</View>
        <Image
          source={{ uri: safeUri }}
          style={{
            width: size - 4,
            height: size - 4,
            borderRadius: borderRadius - 2,
            backgroundColor: loaded ? COLORS.white : 'transparent',
          }}
          contentFit="contain"
          cachePolicy="memory-disk"
          transition={150}
          recyclingKey={safeUri}
          onLoad={() => setLoaded(true)}
          onError={() => setFailed(true)}
        />
      </View>
    );
  }

  return fallbackLayer;
}

const styles = StyleSheet.create({
  imageContainer: {
    borderWidth: 1,
    borderColor: COLORS.border,
    alignItems: 'center',
    justifyContent: 'center',
    overflow: 'hidden',
  },
  fallback: {
    alignItems: 'center',
    justifyContent: 'center',
  },
});
