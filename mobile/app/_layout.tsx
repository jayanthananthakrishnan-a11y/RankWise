import React from 'react';
import { Stack } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { AppDrawer } from '../src/components/AppDrawer';
import { SafetyTermsGate } from '../src/components/SafetyTermsGate';
import { CompareProvider } from '../src/context/CompareContext';
import { COLORS } from '../src/theme';

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <CompareProvider>
        <StatusBar style="dark" />
        <SafetyTermsGate>
          <AppDrawer />
          <Stack
            screenOptions={{
              headerStyle: { backgroundColor: COLORS.surface },
              headerTintColor: COLORS.navy,
              headerTitleStyle: { fontWeight: '700' },
              contentStyle: { backgroundColor: COLORS.background },
            }}
          >
            <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
            <Stack.Screen
              name="shelf-compare"
              options={{
                title: 'At a Shop? Shelf Compare',
                headerBackTitle: 'Home',
              }}
            />
            <Stack.Screen
              name="product/[id]"
              options={{
                title: 'Product Intelligence',
                headerBackTitle: 'Back',
              }}
            />
          </Stack>
        </SafetyTermsGate>
      </CompareProvider>
    </SafeAreaProvider>
  );
}
