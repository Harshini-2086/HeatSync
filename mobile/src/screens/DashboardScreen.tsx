import React from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import { Badge, Button, Card, Eyebrow, Metric, Notice, Screen, SectionTitle, Title } from '../components/UI';
import { useApp } from '../context/AppContext';
import { colors, levelColors, spacing } from '../theme';
import type { ConcernLevel, RootStackParamList } from '../types';

type Props = NativeStackScreenProps<RootStackParamList, 'Dashboard'>;

export function DashboardScreen({ navigation }: Props) {
  const { analysis } = useApp();
  if (!analysis) return <Screen><Notice tone="error">No analysed schedule is loaded.</Notice></Screen>;
  const attention = analysis.tasks.filter((task) => task.level === 'High' || task.level === 'Critical');
  const highest = analysis.tasks.find((task) => task.id === analysis.highest_concern_task_id);
  const levels: ConcernLevel[] = ['Low', 'Moderate', 'High', 'Critical'];
  return (
    <Screen>
      <Eyebrow>Step 5 of 8</Eyebrow>
      <Title>Daily risk dashboard</Title>
      <Text style={styles.subtitle}>{analysis.tasks.length} tasks · {analysis.schedule_date} · {analysis.weather_source} weather</Text>
      <Card>
        <View style={styles.metrics}>
          {levels.map((level) => <Metric key={level} label={level} value={analysis.totals[level]} tint={levelColors[level].strong} />)}
        </View>
      </Card>
      {highest ? (
        <Pressable onPress={() => navigation.navigate('TaskDetails', { taskId: highest.id })}>
          <Card style={styles.highestCard}>
            <View style={styles.row}><Text style={styles.overline}>HIGHEST CONCERN</Text><Badge level={highest.level} /></View>
            <Text style={styles.taskName}>{highest.name}</Text>
            <Text style={styles.meta}>{highest.start_time.slice(0, 5)} · {highest.zone}</Text>
            <Text style={styles.score}>{highest.score}<Text style={styles.scoreUnit}> / 100</Text></Text>
            <Text style={styles.review}>Tap to review verified factors and recommendations →</Text>
          </Card>
        </Pressable>
      ) : null}
      <SectionTitle>Needs supervisor attention</SectionTitle>
      {attention.length ? attention.map((task) => (
        <Pressable key={task.id} onPress={() => navigation.navigate('TaskDetails', { taskId: task.id })}>
          <Card>
            <View style={styles.row}><Text style={styles.taskNameSmall}>{task.name}</Text><Badge level={task.level} /></View>
            <Text style={styles.meta}>{task.start_time.slice(0, 5)} · {task.duration_minutes} min · {task.intensity}</Text>
            <Text style={styles.reason}>{task.main_reasons[0]}</Text>
          </Card>
        </Pressable>
      )) : <Notice>No High or Critical tasks were identified from the available information.</Notice>}
      <Button label="View all tasks" onPress={() => navigation.navigate('TaskList')} />
      <Button label="Original vs revised schedule" variant="secondary" onPress={() => navigation.navigate('ScheduleComparison')} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  subtitle: { color: colors.muted },
  metrics: { flexDirection: 'row', gap: spacing.sm },
  highestCard: { backgroundColor: colors.criticalSoft, borderColor: '#E9B3B3' },
  row: { flexDirection: 'row', alignItems: 'flex-start', justifyContent: 'space-between', gap: spacing.sm },
  overline: { color: colors.critical, fontSize: 11, fontWeight: '900', letterSpacing: 1.2 },
  taskName: { color: colors.ink, fontSize: 22, fontWeight: '900' },
  taskNameSmall: { color: colors.ink, fontSize: 16, fontWeight: '800', flex: 1 },
  meta: { color: colors.muted, fontSize: 13 },
  score: { color: colors.critical, fontSize: 40, fontWeight: '900' },
  scoreUnit: { fontSize: 14, fontWeight: '700' },
  review: { color: colors.critical, fontWeight: '700', fontSize: 12 },
  reason: { color: colors.ink, fontSize: 13, lineHeight: 19 },
});
