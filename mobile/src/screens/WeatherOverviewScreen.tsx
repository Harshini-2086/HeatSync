import React, { useMemo } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import { Button, Card, Eyebrow, Metric, Notice, Screen, SectionTitle, Title } from '../components/UI';
import { useApp } from '../context/AppContext';
import { colors, radius, spacing } from '../theme';
import type { RootStackParamList } from '../types';

type Props = NativeStackScreenProps<RootStackParamList, 'WeatherOverview'>;

export function WeatherOverviewScreen({ navigation }: Props) {
  const { analysis } = useApp();
  const peak = useMemo(() => analysis?.weather.reduce((highest, point) => point.temperature_c > highest.temperature_c ? point : highest), [analysis]);
  if (!analysis || !peak) return <Screen><Notice tone="error">No analysed schedule is loaded.</Notice></Screen>;
  return (
    <Screen>
      <View style={styles.headerRow}>
        <View style={styles.headerText}>
          <Eyebrow>Step 4 of 8</Eyebrow>
          <Title>Weather overview</Title>
        </View>
        <Text style={styles.source}>{analysis.weather_source}</Text>
      </View>
      <Text style={styles.intro}>{analysis.worksite.city} · {analysis.schedule_date}</Text>
      <Card style={styles.heroCard}>
        <Text style={styles.peakLabel}>PEAK HOURLY CONDITIONS</Text>
        <Text style={styles.temperature}>{Math.round(peak.temperature_c)}°</Text>
        <Text style={styles.peakTime}>{new Date(peak.recorded_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</Text>
        <View style={styles.metrics}>
          <Metric label="Humidity" value={`${Math.round(peak.humidity_pct)}%`} />
          <Metric label="Wind" value={`${Math.round(peak.wind_kph)} km/h`} />
          <Metric label="UV index" value={peak.uv_index.toFixed(1)} tint={colors.accent} />
        </View>
      </Card>
      <SectionTitle>Hourly forecast</SectionTitle>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.hourly}>
        {analysis.weather.map((point) => (
          <View key={point.recorded_at} style={[styles.hourCard, point.temperature_c >= 40 && styles.hotHour]}>
            <Text style={styles.hour}>{new Date(point.recorded_at).toLocaleTimeString([], { hour: 'numeric' })}</Text>
            <Text style={styles.hourTemp}>{Math.round(point.temperature_c)}°</Text>
            <Text style={styles.hourUv}>UV {point.uv_index.toFixed(1)}</Text>
          </View>
        ))}
      </ScrollView>
      <Notice tone={analysis.weather_source === 'Live' ? 'info' : 'warning'}>
        Source: {analysis.weather_source}. Scores are calculated by the backend from these stored hourly values. Sample mode keeps the prototype usable offline.
      </Notice>
      <Button label="View risk dashboard" onPress={() => navigation.navigate('Dashboard')} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  headerRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start' },
  headerText: { flex: 1, gap: spacing.xs },
  source: { color: colors.primary, backgroundColor: colors.primarySoft, borderRadius: 99, paddingHorizontal: 12, paddingVertical: 7, fontWeight: '800', overflow: 'hidden' },
  intro: { color: colors.muted },
  heroCard: { backgroundColor: colors.primary, borderColor: colors.primary },
  peakLabel: { color: '#BFD8CC', fontSize: 11, letterSpacing: 1.2, fontWeight: '800' },
  temperature: { color: colors.white, fontSize: 66, fontWeight: '300', lineHeight: 70 },
  peakTime: { color: '#D8E8E1', fontWeight: '700' },
  metrics: { flexDirection: 'row', backgroundColor: 'rgba(255,255,255,0.92)', borderRadius: radius.sm, padding: spacing.md, gap: spacing.md },
  hourly: { gap: spacing.sm, paddingRight: spacing.md },
  hourCard: { width: 82, backgroundColor: colors.card, borderColor: colors.border, borderWidth: 1, borderRadius: radius.md, padding: spacing.sm, gap: spacing.xs },
  hotHour: { backgroundColor: colors.highSoft, borderColor: '#EFC2A8' },
  hour: { color: colors.muted, fontSize: 12 },
  hourTemp: { color: colors.ink, fontSize: 22, fontWeight: '900' },
  hourUv: { color: colors.accent, fontSize: 11, fontWeight: '700' },
});
