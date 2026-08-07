import React, { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';
import * as DocumentPicker from 'expo-document-picker';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import { api } from '../api';
import { Button, Card, Eyebrow, Metric, Notice, Screen, Title } from '../components/UI';
import { useApp } from '../context/AppContext';
import { colors, spacing } from '../theme';
import type { RootStackParamList, ValidationResult } from '../types';

type Props = NativeStackScreenProps<RootStackParamList, 'ExcelUpload'>;
type Asset = { uri: string; name: string; mimeType?: string };

export function ExcelUploadScreen({ navigation }: Props) {
  const { worksite, setScheduleId, refreshAnalysis } = useApp();
  const [asset, setAsset] = useState<Asset | null>(null);
  const [validation, setValidation] = useState<ValidationResult | null>(null);
  const [busy, setBusy] = useState<'pick' | 'upload' | null>(null);
  const [error, setError] = useState('');

  const pick = async () => {
    if (!worksite) return;
    setBusy('pick');
    setError('');
    setValidation(null);
    try {
      const result = await DocumentPicker.getDocumentAsync({
        type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        copyToCacheDirectory: true,
        multiple: false,
      });
      if (result.canceled) return;
      const selected = result.assets[0];
      const nextAsset = { uri: selected.uri, name: selected.name, mimeType: selected.mimeType };
      setAsset(nextAsset);
      setValidation(await api.validateSchedule(worksite.id, nextAsset));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'The workbook could not be validated');
    } finally {
      setBusy(null);
    }
  };

  const analyse = async () => {
    if (!worksite || !asset || !validation?.is_valid) return;
    setBusy('upload');
    setError('');
    try {
      const result = await api.uploadSchedule(worksite.id, asset);
      setScheduleId(result.schedule_id);
      await refreshAnalysis(result.schedule_id);
      navigation.replace('WeatherOverview');
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'The schedule could not be analysed');
    } finally {
      setBusy(null);
    }
  };

  return (
    <Screen>
      <Eyebrow>Step 3 of 8</Eyebrow>
      <Title>Upload daily schedule</Title>
      <Text style={styles.intro}>Choose an Excel workbook. Every row is validated; invalid rows are never silently dropped.</Text>
      <Card style={styles.dropCard}>
        <Text style={styles.fileIcon}>XLSX</Text>
        <Text style={styles.fileName}>{asset?.name ?? 'No workbook selected'}</Text>
        <Text style={styles.fileHint}>Required: 14 schedule columns · one workday</Text>
        <Button label={asset ? 'Choose another file' : 'Choose Excel file'} variant="secondary" busy={busy === 'pick'} onPress={pick} />
      </Card>
      {validation ? (
        <Card>
          <View style={styles.metrics}>
            <Metric label="Rows" value={validation.total_rows} />
            <Metric label="Valid" value={validation.valid_rows} tint={colors.low} />
            <Metric label="Invalid" value={validation.invalid_rows} tint={validation.invalid_rows ? colors.critical : colors.low} />
          </View>
          <Notice tone={validation.is_valid ? 'info' : 'error'}>{validation.is_valid ? 'Workbook is ready for analysis.' : 'Fix every listed error, then upload the corrected workbook.'}</Notice>
          {validation.missing_columns.map((column) => <Text key={column} style={styles.errorText}>Missing column: {column}</Text>)}
          {validation.errors.slice(0, 20).map((item, index) => <Text key={`${item.message}-${index}`} style={styles.errorText}>• {item.message}</Text>)}
        </Card>
      ) : null}
      {error ? <Notice tone="error">{error}</Notice> : null}
      <Button label="Analyse schedule" disabled={!validation?.is_valid} busy={busy === 'upload'} onPress={analyse} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  intro: { color: colors.muted, fontSize: 15, lineHeight: 22 },
  dropCard: { alignItems: 'center', paddingVertical: spacing.lg },
  fileIcon: { color: colors.primary, backgroundColor: colors.primarySoft, fontSize: 12, fontWeight: '900', paddingHorizontal: 14, paddingVertical: 10, borderRadius: 10, overflow: 'hidden' },
  fileName: { color: colors.ink, fontSize: 17, fontWeight: '800', textAlign: 'center' },
  fileHint: { color: colors.muted, fontSize: 12 },
  metrics: { flexDirection: 'row', gap: spacing.md },
  errorText: { color: colors.critical, fontSize: 13, lineHeight: 19 },
});
