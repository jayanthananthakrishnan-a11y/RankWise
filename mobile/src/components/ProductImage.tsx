import React, { useState } from 'react';
import { Image, StyleSheet, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { CATEGORY_ICONS, COLORS } from '../theme';

interface ProductImageProps {
  imageUrl: string | null | undefined;
  category: string;
  size?: number;
  borderRadius?: number;
}

export function ProductImage({
  imageUrl,
  category,
  size = 64,
  borderRadius = 14,
}: ProductImageProps) {
  const [failed, setFailed] = useState(false);
  const catStyle = CATEGORY_ICONS[category] || {
    icon: 'fast-food',
    tint: COLORS.emerald,
    bg: COLORS.emeraldTint,
  };

  if (imageUrl && !failed) {
    return (
      <View
        style={[
          styles.imageContainer,
          { width: size, height: size, borderRadius, backgroundColor: COLORS.white },
        ]}
      >
        <Image
          source={{ uri: imageUrl }}
          style={{ width: size - 4, height: size - 4, borderRadius: borderRadius - 2 }}
          resizeMode="contain"
          onError={() => setFailed(true)}
        />
      </View>
    );
  }

  return (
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
