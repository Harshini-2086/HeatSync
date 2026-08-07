import React from 'react';
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View, type ViewStyle } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { colors, levelColors, radius, spacing } from '../theme';
import type { ConcernLevel } from '../types';

export function Screen({ children, scroll = true }: React.PropsWithChildren<{ scroll?: boolean }>) {
  return (
    <SafeAreaView style={styles.safe} edges={['bottom']}>
      {scroll ? <ScrollView contentContainerStyle={styles.content}>{children}</ScrollView> : <View style={styles.content}>{children}</View>}
    </SafeAreaView>
  );
}

export function Eyebrow({ children }: React.PropsWithChildren) {
  return <Text style={styles.eyebrow}>{children}</Text>;
}

export function Title({ children }: React.PropsWithChildren) {
  return <Text style={styles.title}>{children}</Text>;
}

export function SectionTitle({ children }: React.PropsWithChildren) {
  return <Text style={styles.sectionTitle}>{children}</Text>;
}

export function Card({ children, style }: React.PropsWithChildren<{ style?: ViewStyle }>) {
  return <View style={[styles.card, style]}>{children}</View>;
}

export function Button({
  label,
  onPress,
  variant = 'primary',
  disabled = false,
  busy = false,
}: {
  label: string;
  onPress: () => void;
  variant?: 'primary' | 'secondary' | 'danger' | 'ghost';
  disabled?: boolean;
  busy?: boolean;
}) {
  return (
    <Pressable
      accessibilityRole="button"
      disabled={disabled || busy}
      onPress={onPress}
      style={({ pressed }) => [styles.button, styles[`button_${variant}`], (disabled || busy) && styles.disabled, pressed && styles.pressed]}
    >
      {busy ? <ActivityIndicator color={variant === 'primary' ? colors.white : colors.primary} /> : <Text style={[styles.buttonText, styles[`buttonText_${variant}`]]}>{label}</Text>}
    </Pressable>
  );
}

export function Badge({ level }: { level: ConcernLevel }) {
  const palette = levelColors[level];
  return <Text style={[styles.badge, { color: palette.strong, backgroundColor: palette.soft }]}>{level}</Text>;
}

export function Metric({ label, value, tint = colors.primary }: { label: string; value: string | number; tint?: string }) {
  return (
    <View style={styles.metric}>
      <Text style={[styles.metricValue, { color: tint }]}>{value}</Text>
      <Text style={styles.metricLabel}>{label}</Text>
    </View>
  );
}

export function Notice({ children, tone = 'info' }: React.PropsWithChildren<{ tone?: 'info' | 'warning' | 'error' }>) {
  const toneStyle = tone === 'error' ? styles.noticeError : tone === 'warning' ? styles.noticeWarning : styles.noticeInfo;
  return <Text style={[styles.notice, toneStyle]}>{children}</Text>;
}

const styles = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.canvas },
  content: { padding: spacing.md, paddingBottom: spacing.xl, gap: spacing.md },
  eyebrow: { color: colors.accent, fontSize: 12, fontWeight: '800', letterSpacing: 1.4, textTransform: 'uppercase' },
  title: { color: colors.ink, fontSize: 30, fontWeight: '800', lineHeight: 36, letterSpacing: -0.6 },
  sectionTitle: { color: colors.ink, fontSize: 18, fontWeight: '800', marginTop: spacing.xs },
  card: { backgroundColor: colors.card, borderColor: colors.border, borderWidth: 1, borderRadius: radius.md, padding: spacing.md, gap: spacing.sm },
  button: { minHeight: 50, borderRadius: radius.md, alignItems: 'center', justifyContent: 'center', paddingHorizontal: spacing.md },
  button_primary: { backgroundColor: colors.primary },
  button_secondary: { backgroundColor: colors.primarySoft, borderWidth: 1, borderColor: '#A9C8B8' },
  button_danger: { backgroundColor: colors.criticalSoft, borderWidth: 1, borderColor: '#E5AFAF' },
  button_ghost: { backgroundColor: colors.card, borderWidth: 1, borderColor: colors.border },
  buttonText: { fontWeight: '800', fontSize: 15 },
  buttonText_primary: { color: colors.white },
  buttonText_secondary: { color: colors.primary },
  buttonText_danger: { color: colors.critical },
  buttonText_ghost: { color: colors.ink },
  disabled: { opacity: 0.45 },
  pressed: { opacity: 0.82 },
  badge: { alignSelf: 'flex-start', overflow: 'hidden', borderRadius: 99, paddingHorizontal: 10, paddingVertical: 5, fontWeight: '800', fontSize: 12 },
  metric: { flex: 1, minWidth: 70, gap: 2 },
  metricValue: { fontSize: 26, fontWeight: '900' },
  metricLabel: { color: colors.muted, fontSize: 12, lineHeight: 16 },
  notice: { borderRadius: radius.sm, padding: spacing.md, fontSize: 13, lineHeight: 19, overflow: 'hidden' },
  noticeInfo: { color: colors.primary, backgroundColor: colors.primarySoft },
  noticeWarning: { color: '#744E06', backgroundColor: colors.moderateSoft },
  noticeError: { color: colors.critical, backgroundColor: colors.criticalSoft },
});

export const uiStyles = styles;
