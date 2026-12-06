import React from 'react';
import { StyleSheet, View } from 'react-native';
import Svg, { Circle, Ellipse, Line, Path, Rect } from 'react-native-svg';

export interface CategoryBadgeTheme {
  bg: string;
  border: string;
  primary: string;
  secondary: string;
}

export const CATEGORY_THEMES: Record<string, CategoryBadgeTheme> = {
  chocolate_and_confectionery: {
    bg: '#FEF3C7',
    border: '#FDE68A',
    primary: '#78350F',
    secondary: '#D97706',
  },
  biscuits_and_cookies: {
    bg: '#FFFBEB',
    border: '#FDE68A',
    primary: '#B45309',
    secondary: '#78350F',
  },
  chips_and_savoury: {
    bg: '#FFEDD5',
    border: '#FED7AA',
    primary: '#C2410C',
    secondary: '#F59E0B',
  },
  ice_cream_and_frozen_desserts: {
    bg: '#E0F2FE',
    border: '#BAE6FD',
    primary: '#0369A1',
    secondary: '#D97706',
  },
  packaged_beverages: {
    bg: '#CCFBF1',
    border: '#99F6E4',
    primary: '#0F766E',
    secondary: '#0EA5E9',
  },
  breakfast_cereals_and_bars: {
    bg: '#ECFDF5',
    border: '#A7F3D0',
    primary: '#059669',
    secondary: '#047857',
  },
  dairy_and_spreads: {
    bg: '#EFF6FF',
    border: '#BFDBFE',
    primary: '#1D4ED8',
    secondary: '#0284C7',
  },
  instant_and_ready_to_eat: {
    bg: '#FFE4E6',
    border: '#FECDD3',
    primary: '#BE123C',
    secondary: '#F97316',
  },
};

const DEFAULT_THEME: CategoryBadgeTheme = {
  bg: '#ECFDF5',
  border: '#A7F3D0',
  primary: '#059669',
  secondary: '#0F172A',
};

interface CategoryIconProps {
  category: string;
  size?: number;
}

export function CategoryIcon({ category, size = 28 }: CategoryIconProps) {
  const theme = CATEGORY_THEMES[category] || DEFAULT_THEME;

  const renderArtwork = () => {
    switch (category) {
      case 'chocolate_and_confectionery':
        // Segmented chocolate bar with foil peel corner
        return (
          <Svg width={size} height={size} viewBox="0 0 36 36" fill="none">
            <Rect x={7} y={5} width={22} height={26} rx={3} fill={theme.primary} />
            <Rect x={10} y={8} width={7} height={5.5} rx={1} fill="#92400E" />
            <Rect x={19} y={8} width={7} height={5.5} rx={1} fill="#92400E" />
            <Rect x={10} y={15.2} width={7} height={5.5} rx={1} fill="#92400E" />
            <Rect x={19} y={15.2} width={7} height={5.5} rx={1} fill="#92400E" />
            {/* Gold foil wrapper */}
            <Path d="M6 21L30 18.5V29C30 30.7 28.7 32 27 32H9C7.3 32 6 30.7 6 29V21Z" fill={theme.secondary} />
            <Path d="M6 21L13 17L16 20.2L6 21Z" fill="#FDE68A" />
          </Svg>
        );

      case 'biscuits_and_cookies':
        // Round golden cookie with chocolate chips and bite mark
        return (
          <Svg width={size} height={size} viewBox="0 0 36 36" fill="none">
            <Path
              d="M18 5C10.8 5 5 10.8 5 18C5 25.2 10.8 31 18 31C25.2 31 31 25.2 31 18C31 16.5 30.7 15.1 30.2 13.8C28.4 14.3 26.6 13.2 26.1 11.4C25.9 10.7 26.0 9.9 26.3 9.2C24.2 6.6 21.3 5 18 5Z"
              fill="#F59E0B"
              stroke={theme.primary}
              strokeWidth={1.6}
            />
            <Circle cx={13} cy={13.5} r={2} fill={theme.secondary} />
            <Circle cx={20.5} cy={12} r={1.7} fill={theme.secondary} />
            <Circle cx={15} cy={22.5} r={2.2} fill={theme.secondary} />
            <Circle cx={23.5} cy={21} r={1.8} fill={theme.secondary} />
            <Circle cx={19} cy={17.5} r={1.5} fill={theme.secondary} />
          </Svg>
        );

      case 'chips_and_savoury':
        // Crisp snack pouch + wavy potato chip
        return (
          <Svg width={size} height={size} viewBox="0 0 36 36" fill="none">
            <Path
              d="M9 7L24 7L23 28.5H10L9 7Z"
              fill={theme.primary}
              stroke="#9A3412"
              strokeWidth={1.4}
              strokeLinejoin="round"
            />
            <Line x1={8.5} y1={7} x2={24.5} y2={7} stroke="#FDBA74" strokeWidth={2.4} strokeLinecap="round" />
            <Line x1={9.5} y1={28.5} x2={23.5} y2={28.5} stroke="#FDBA74" strokeWidth={2.4} strokeLinecap="round" />
            <Circle cx={16.5} cy={17.5} r={4.5} fill="#FDE047" />
            {/* Crunchy golden chip */}
            <Ellipse
              cx={26}
              cy={24}
              rx={5.5}
              ry={4}
              fill="#FBBF24"
              stroke="#B45309"
              strokeWidth={1.4}
            />
          </Svg>
        );

      case 'ice_cream_and_frozen_desserts':
        // Waffle cone with two chilled scoops
        return (
          <Svg width={size} height={size} viewBox="0 0 36 36" fill="none">
            <Path d="M12.5 17.5L18 32L23.5 17.5H12.5Z" fill="#F59E0B" stroke="#B45309" strokeWidth={1.4} strokeLinejoin="round" />
            <Line x1={15} y1={22} x2={21} y2={22} stroke="#B45309" strokeWidth={1.1} />
            <Line x1={16.5} y1={26} x2={19.5} y2={26} stroke="#B45309" strokeWidth={1.1} />
            <Circle cx={14.5} cy={14} r={5} fill="#38BDF8" stroke={theme.primary} strokeWidth={1.4} />
            <Circle cx={21.5} cy={14} r={5} fill="#BAE6FD" stroke={theme.primary} strokeWidth={1.4} />
            <Circle cx={18} cy={9.8} r={5} fill="#0EA5E9" stroke={theme.primary} strokeWidth={1.4} />
          </Svg>
        );

      case 'packaged_beverages':
        // Chilled drink cup with straw & ice/droplet accent
        return (
          <Svg width={size} height={size} viewBox="0 0 36 36" fill="none">
            <Path d="M20 4L18.5 12" stroke="#0F172A" strokeWidth={2} strokeLinecap="round" />
            <Path d="M20 4L25 3" stroke="#0F172A" strokeWidth={2} strokeLinecap="round" />
            <Path d="M10.5 12H25.5L23.5 30.5H12.5L10.5 12Z" fill="#2DD4BF" stroke={theme.primary} strokeWidth={1.6} strokeLinejoin="round" />
            <Rect x={9.5} y={10} width={17} height={3} rx={1.5} fill={theme.primary} />
            <Path d="M18 16.5C18 16.5 21 19.6 21 21.6C21 23.3 19.7 24.6 18 24.6C16.3 24.6 15 23.3 15 21.6C15 19.6 18 16.5 18 16.5Z" fill="#FFFFFF" />
          </Svg>
        );

      case 'breakfast_cereals_and_bars':
        // Cereal bowl with spoon & oat grain stalk
        return (
          <Svg width={size} height={size} viewBox="0 0 36 36" fill="none">
            <Line x1={23.5} y1={14} x2={28.5} y2={6.5} stroke="#0F172A" strokeWidth={2.2} strokeLinecap="round" />
            <Circle cx={13} cy={14.5} r={2.2} fill="#F59E0B" />
            <Circle cx={18} cy={13.5} r={2.3} fill="#10B981" />
            <Circle cx={22} cy={15} r={2} fill="#F59E0B" />
            <Path
              d="M7 17H29C29 24.2 24.1 29.5 18 29.5C11.9 29.5 7 24.2 7 17Z"
              fill={theme.primary}
              stroke={theme.secondary}
              strokeWidth={1.5}
            />
            <Rect x={13.5} y={29.5} width={9} height={2.5} rx={1.2} fill={theme.secondary} />
          </Svg>
        );

      case 'dairy_and_spreads':
        // Clean milk carton + spread jar silhouette
        return (
          <Svg width={size} height={size} viewBox="0 0 36 36" fill="none">
            <Path d="M8 12L11 7H19L22 12V30H8V12Z" fill="#FFFFFF" stroke={theme.primary} strokeWidth={1.6} strokeLinejoin="round" />
            <Rect x={8} y={18} width={14} height={7} fill="#93C5FD" />
            <Line x1={8} y1={12} x2={22} y2={12} stroke={theme.primary} strokeWidth={1.5} />
            {/* Spread jar */}
            <Rect x={20} y={17} width={10} height={13} rx={2.5} fill="#FDE68A" stroke="#D97706" strokeWidth={1.4} />
            <Rect x={21} y={14.5} width={8} height={3} rx={1} fill={theme.primary} />
          </Svg>
        );

      case 'instant_and_ready_to_eat':
        // Steaming bowl of noodles / ready meal
        return (
          <Svg width={size} height={size} viewBox="0 0 36 36" fill="none">
            <Path d="M13 6.5C12 8.2 14 9.5 13 11.5" stroke={theme.secondary} strokeWidth={1.7} strokeLinecap="round" />
            <Path d="M18 5.5C17 7.5 19 9 18 11.5" stroke={theme.secondary} strokeWidth={1.7} strokeLinecap="round" />
            <Path d="M23 6.5C22 8.2 24 9.5 23 11.5" stroke={theme.secondary} strokeWidth={1.7} strokeLinecap="round" />
            <Line x1={21} y1={16} x2={30} y2={9.5} stroke="#0F172A" strokeWidth={1.8} strokeLinecap="round" />
            <Line x1={23} y1={17} x2={31} y2={13} stroke="#0F172A" strokeWidth={1.8} strokeLinecap="round" />
            <Path
              d="M7 17H29C29 24.5 24 29.8 18 29.8C12 29.8 7 24.5 7 17Z"
              fill={theme.primary}
              stroke="#881337"
              strokeWidth={1.5}
            />
            <Path d="M11 19.5H25" stroke="#FDA4AF" strokeWidth={1.6} strokeLinecap="round" />
          </Svg>
        );

      default:
        return (
          <Svg width={size} height={size} viewBox="0 0 36 36" fill="none">
            <Rect x={7} y={7} width={9} height={9} rx={2.5} fill={theme.primary} />
            <Rect x={20} y={7} width={9} height={9} rx={2.5} fill={theme.secondary} />
            <Rect x={7} y={20} width={9} height={9} rx={2.5} fill={theme.secondary} />
            <Rect x={20} y={20} width={9} height={9} rx={2.5} fill={theme.primary} />
          </Svg>
        );
    }
  };

  return (
    <View
      style={[
        styles.badge,
        {
          backgroundColor: theme.bg,
          borderColor: theme.border,
        },
      ]}
    >
      {renderArtwork()}
    </View>
  );
}

const styles = StyleSheet.create({
  badge: {
    width: 48,
    height: 48,
    borderRadius: 14,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
