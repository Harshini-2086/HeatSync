import React, { useMemo, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import { Badge, Card, Eyebrow, Notice, Screen, Title } from '../components/UI';
import { useApp } from '../context/AppContext';
import { colors, levelColors, radius, spacing } from '../theme';
import type { ConcernLevel, RootStackParamList } from '../types';

type Props = NativeStackScreenProps<RootStackParamList, 'TaskList'>;
const filters: Array<'All' | ConcernLevel> = ['All', 'Critical', 'High', 'Moderate', 'Low'];

export function TaskListScreen({ navigation }: Props) {
  const { analysis } = useApp();
  const [filter, setFilter] = useState<'All' | ConcernLevel>('All');
  const tasks = useMemo(() => analysis?.tasks.filter((task) => filter === 'All' || task.level === filter) ?? [], [analysis, filter]);
  if (!analysis) return <Screen><Notice tone="error">No analysed schedule is loaded.</Notice></Screen>;
  return (
    <Screen>
      <Eyebrow>Step 6 of 8</Eyebrow>
      <Title>Task list</Title>
      <View style={styles.filters}>
        {filters.map((item) => (
          <Pressable key={item} onPress={() => setFilter(item)} style={[styles.filter, filter === item && styles.filterActive]}>
            <Text style={[styles.filterText, filter === item && styles.filterTextActive]}>{item}</Text>
          </Pressable>
        ))}
      </View>
      {tasks.map((task) => {
        const palette = levelColors[task.level];
        return (
          <Pressable key={task.id} onPress={() => navigation.navigate('TaskDetails', { taskId: task.id })}>
            <Card style={{ borderLeftColor: palette.strong, borderLeftWidth: 5 }}>
              <View style={styles.row}>
                <View style={styles.nameWrap}><Text style={styles.taskId}>{task.task_id}</Text><Text style={styles.name}>{task.name}</Text></View>
                <Text style={[styles.score, { color: palette.strong }]}>{task.score}</Text>
              </View>
              <View style={styles.row}><Text style={styles.meta}>{task.start_time.slice(0, 5)} · {task.duration_minutes} min</Text><Badge level={task.level} /></View>
              <Text style={styles.meta}>{task.zone}</Text>
              <Text style={styles.meta}>{task.intensity} · {task.worker_team}</Text>
            </Card>
          </Pressable>
        );
      })}
      {!tasks.length ? <Notice>No tasks match this filter.</Notice> : null}
    </Screen>
  );
}

const styles = StyleSheet.create({
  filters: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs },
  filter: { paddingHorizontal: 12, paddingVertical: 8, borderRadius: 99, borderColor: colors.border, borderWidth: 1, backgroundColor: colors.card },
  filterActive: { backgroundColor: colors.primary, borderColor: colors.primary },
  filterText: { color: colors.muted, fontWeight: '700', fontSize: 12 },
  filterTextActive: { color: colors.white },
  row: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', gap: spacing.sm },
  nameWrap: { flex: 1, gap: 2 },
  taskId: { color: colors.muted, fontSize: 10, fontWeight: '800', letterSpacing: 1 },
  name: { color: colors.ink, fontSize: 17, fontWeight: '900' },
  score: { fontSize: 32, fontWeight: '900', minWidth: 46, textAlign: 'right' },
  meta: { color: colors.muted, fontSize: 13 },
});
