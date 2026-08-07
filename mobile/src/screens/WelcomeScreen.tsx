import React, { useEffect, useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import { api, API_BASE } from '../api';
import { Button, Card, Eyebrow, Notice, Screen, Title } from '../components/UI';
import { useApp } from '../context/AppContext';
import { colors, spacing } from '../theme';
import type { RootStackParamList } from '../types';

type Props = NativeStackScreenProps<RootStackParamList, 'Welcome'>;

export function WelcomeScreen({ navigation }: Props) {
  const { worksite, setWorksite, setScheduleId, refreshAnalysis } = useApp();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api.listWorksites().then((items) => {
      if (!worksite && items[0]) setWorksite(items[0]);
    }).catch(() => undefined);
  }, [setWorksite, worksite]);

  const useSample = async () => {
    setBusy('sample');
    setError('');
    try {
      const result = await api.useSampleData();
      setScheduleId(result.schedule_id);
      await refreshAnalysis(result.schedule_id);
      navigation.navigate('WeatherOverview');
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Sample data could not be loaded');
    } finally {
      setBusy(null);
    }
  };

  const previous = async () => {
    setBusy('previous');
    setError('');
    try {
      const schedules = await api.listSchedules();
      if (!schedules[0]) throw new Error('No previous analysis is available yet');
      setScheduleId(schedules[0].id);
      await refreshAnalysis(schedules[0].id);
      navigation.navigate('Dashboard');
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Previous analyses could not be loaded');
    } finally {
      setBusy(null);
    }
  };

  return (
    <Screen>
      <View style={styles.brandRow}>
        <View style={styles.mark}><Text style={styles.markText}>HS</Text></View>
        <Text style={styles.brand}>HEATSYNC AI</Text>
      </View>
      <View style={styles.hero}>
        <Eyebrow>Daily heat-risk decisions</Eyebrow>
        <Title>Plan the workday around heat, not guesswork.</Title>
        <Text style={styles.lead}>Upload a schedule, review verified risk factors, and approve only conflict-free changes.</Text>
      </View>
      <Card>
        <Text style={styles.cardLabel}>ACTIVE WORKSITE</Text>
        <Text style={styles.siteName}>{worksite?.name ?? 'No worksite configured'}</Text>
        <Text style={styles.siteMeta}>{worksite ? `${worksite.city}  ·  ${worksite.latitude.toFixed(4)}, ${worksite.longitude.toFixed(4)}` : 'Create a worksite to upload a schedule.'}</Text>
        <Button label={worksite ? 'Edit worksite setup' : 'Set up worksite'} variant="ghost" onPress={() => navigation.navigate('WorksiteSetup')} />
      </Card>
      {error ? <Notice tone="error">{error}</Notice> : null}
      <View style={styles.actions}>
        <Button label="Upload schedule" disabled={!worksite} onPress={() => navigation.navigate('ExcelUpload')} />
        <Button label="Use sample data" variant="secondary" busy={busy === 'sample'} onPress={useSample} />
        <Button label="View previous analysis" variant="ghost" busy={busy === 'previous'} onPress={previous} />
      </View>
      <Notice tone="warning">Decision support only. HeatSync does not declare work medically safe or replace supervisors, safety officers, or official rules.</Notice>
      <Text style={styles.endpoint}>Backend: {API_BASE}</Text>
    </Screen>
  );
}

const styles = StyleSheet.create({
  brandRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  mark: { width: 38, height: 38, borderRadius: 12, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.primary },
  markText: { color: colors.white, fontWeight: '900', fontSize: 13 },
  brand: { color: colors.primary, fontSize: 13, fontWeight: '900', letterSpacing: 1.6 },
  hero: { gap: spacing.sm, paddingVertical: spacing.sm },
  lead: { color: colors.muted, fontSize: 16, lineHeight: 24 },
  cardLabel: { color: colors.muted, fontSize: 11, fontWeight: '800', letterSpacing: 1.2 },
  siteName: { color: colors.ink, fontSize: 20, fontWeight: '800' },
  siteMeta: { color: colors.muted, fontSize: 13 },
  actions: { gap: spacing.sm },
  endpoint: { color: colors.muted, fontSize: 10, textAlign: 'center' },
});

