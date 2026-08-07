import React, { useState } from 'react';
import { StyleSheet, Text, TextInput } from 'react-native';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import { api } from '../api';
import { Button, Card, Eyebrow, Notice, Screen, Title } from '../components/UI';
import { useApp } from '../context/AppContext';
import { colors, radius, spacing } from '../theme';
import type { RootStackParamList } from '../types';

type Props = NativeStackScreenProps<RootStackParamList, 'WorksiteSetup'>;

export function WorksiteSetupScreen({ navigation }: Props) {
  const { worksite, setWorksite } = useApp();
  const [name, setName] = useState(worksite?.name ?? 'HeatSync Demo Worksite');
  const [city, setCity] = useState(worksite?.city ?? 'Dubai');
  const [latitude, setLatitude] = useState(String(worksite?.latitude ?? 25.2048));
  const [longitude, setLongitude] = useState(String(worksite?.longitude ?? 55.2708));
  const [workingStart, setWorkingStart] = useState(worksite?.working_start?.slice(0, 5) ?? '06:00');
  const [workingEnd, setWorkingEnd] = useState(worksite?.working_end?.slice(0, 5) ?? '18:00');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const save = async () => {
    setBusy(true);
    setError('');
    try {
      const lat = Number(latitude);
      const lng = Number(longitude);
      if (!name.trim() || !city.trim() || Number.isNaN(lat) || Number.isNaN(lng)) throw new Error('Enter a name, city, latitude, and longitude');
      const created = await api.createWorksite({
        name: name.trim(), city: city.trim(), latitude: lat, longitude: lng,
        working_start: workingStart, working_end: workingEnd,
      });
      setWorksite(created);
      navigation.replace('ExcelUpload');
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'The worksite could not be saved');
    } finally {
      setBusy(false);
    }
  };

  const field = (label: string, value: string, setter: (value: string) => void, keyboardType: 'default' | 'decimal-pad' = 'default') => (
    <>
      <Text style={styles.label}>{label}</Text>
      <TextInput value={value} onChangeText={setter} keyboardType={keyboardType} style={styles.input} placeholderTextColor={colors.muted} />
    </>
  );

  return (
    <Screen>
      <Eyebrow>Step 2 of 8</Eyebrow>
      <Title>Worksite setup</Title>
      <Text style={styles.intro}>Location drives the hourly forecast. Working hours bound the recommendation search.</Text>
      <Card>
        {field('Worksite name', name, setName)}
        {field('City', city, setCity)}
        {field('Latitude', latitude, setLatitude, 'decimal-pad')}
        {field('Longitude', longitude, setLongitude, 'decimal-pad')}
        {field('Working day starts', workingStart, setWorkingStart)}
        {field('Working day ends', workingEnd, setWorkingEnd)}
      </Card>
      <Card>
        <Text style={styles.zoneTitle}>4 work zones</Text>
        <Text style={styles.zoneText}>Open loading yard · Covered inspection · Garden/maintenance · Covered equipment</Text>
        <Text style={styles.hint}>The prototype seeds the specified shade, surface, airflow, water, and rest-area values for these zones.</Text>
      </Card>
      {error ? <Notice tone="error">{error}</Notice> : null}
      <Button label="Save and continue" busy={busy} onPress={save} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  intro: { color: colors.muted, fontSize: 15, lineHeight: 22 },
  label: { color: colors.ink, fontWeight: '700', fontSize: 13, marginTop: spacing.xs },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: 12, color: colors.ink, backgroundColor: '#FBFCFA' },
  zoneTitle: { color: colors.primary, fontWeight: '900', fontSize: 18 },
  zoneText: { color: colors.ink, lineHeight: 21 },
  hint: { color: colors.muted, fontSize: 12, lineHeight: 18 },
});
