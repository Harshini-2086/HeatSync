import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import { Button, Card, Eyebrow, Metric, Notice, Screen, Title } from '../components/UI';
import { useApp } from '../context/AppContext';
import { colors, spacing } from '../theme';
import type { RootStackParamList } from '../types';

type Props = NativeStackScreenProps<RootStackParamList, 'ScheduleComparison'>;

export function ScheduleComparisonScreen({ navigation }: Props) {
  const { analysis } = useApp();
  if (!analysis) return <Screen><Notice tone="error">No analysed schedule is loaded.</Notice></Screen>;
  const comparison = analysis.comparison;
  return (
    <Screen>
      <Eyebrow>Step 8 of 8</Eyebrow>
      <Title>Original vs revised</Title>
      <Text style={styles.subtitle}>Only supervisor-accepted or modified recommendations appear in the revised schedule.</Text>
      <Card>
        <View style={styles.metrics}>
          <Metric label="Critical before" value={comparison.critical_before} tint={colors.critical} />
          <Metric label="Critical after" value={comparison.critical_after} tint={comparison.critical_after < comparison.critical_before ? colors.low : colors.critical} />
          <Metric label="Conflicts resolved" value={comparison.conflicts_resolved} tint={colors.primary} />
        </View>
      </Card>
      {!comparison.changes.length ? <Notice tone="warning">No recommendation has been accepted yet. Return to a flagged task to accept, reject, or modify an option.</Notice> : null}
      {comparison.changes.map((change) => (
        <Card key={`${change.task_id}-${change.revised_time}`}>
          <Text style={styles.taskId}>{change.task_id}</Text>
          <Text style={styles.name}>{change.task_name}</Text>
          <View style={styles.compareRow}>
            <View style={styles.column}>
              <Text style={styles.columnTitle}>ORIGINAL</Text>
              <Text style={styles.score}>{change.original_score}</Text>
              <Text style={styles.detail}>{new Date(change.original_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</Text>
              <Text style={styles.detail}>{change.original_zone}</Text>
            </View>
            <Text style={styles.arrow}>→</Text>
            <View style={styles.column}>
              <Text style={[styles.columnTitle, { color: colors.low }]}>REVISED</Text>
              <Text style={[styles.score, { color: change.revised_score < change.original_score ? colors.low : colors.ink }]}>{change.revised_score}</Text>
              <Text style={styles.detail}>{change.revised_time ? new Date(change.revised_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : 'No time change'}</Text>
              <Text style={styles.detail}>{change.revised_zone}</Text>
            </View>
          </View>
        </Card>
      ))}
      <Notice>Accepted changes preserve the backend’s verified conflict status and deadline check. The supervisor remains responsible for the final schedule.</Notice>
      <Button label="Back to dashboard" onPress={() => navigation.navigate('Dashboard')} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  subtitle: { color: colors.muted, lineHeight: 21 },
  metrics: { flexDirection: 'row', gap: spacing.md },
  taskId: { color: colors.muted, fontSize: 10, fontWeight: '800', letterSpacing: 1 },
  name: { color: colors.ink, fontSize: 17, fontWeight: '900' },
  compareRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  column: { flex: 1, gap: 4 },
  columnTitle: { color: colors.muted, fontSize: 10, fontWeight: '900', letterSpacing: 1 },
  score: { color: colors.ink, fontSize: 32, fontWeight: '900' },
  detail: { color: colors.muted, fontSize: 12, lineHeight: 17 },
  arrow: { color: colors.muted, fontSize: 24 },
});
