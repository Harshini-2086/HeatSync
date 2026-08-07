import React, { useState } from 'react';
import { StyleSheet, Text, TextInput, View } from 'react-native';
import type { NativeStackScreenProps } from '@react-navigation/native-stack';
import { api } from '../api';
import { Badge, Button, Card, Eyebrow, Notice, Screen, SectionTitle, Title } from '../components/UI';
import { useApp } from '../context/AppContext';
import { colors, levelColors, radius, spacing } from '../theme';
import type { Recommendation, RootStackParamList } from '../types';

type Props = NativeStackScreenProps<RootStackParamList, 'TaskDetails'>;

function LabelValue({ label, value }: { label: string; value: string | number | null }) {
  return <View style={styles.labelRow}><Text style={styles.label}>{label}</Text><Text style={styles.value}>{value ?? 'None'}</Text></View>;
}

export function TaskDetailsScreen({ route, navigation }: Props) {
  const { analysis, refreshAnalysis } = useApp();
  const task = analysis?.tasks.find((item) => item.id === route.params.taskId);
  const [busy, setBusy] = useState<number | null>(null);
  const [error, setError] = useState('');
  const [modifyId, setModifyId] = useState<number | null>(null);
  const [modifiedTime, setModifiedTime] = useState('');
  const [question, setQuestion] = useState('');
  const [answer, setAnswer] = useState('');
  const [asking, setAsking] = useState(false);
  if (!analysis || !task) return <Screen><Notice tone="error">Task analysis could not be found.</Notice></Screen>;
  const palette = levelColors[task.level];

  const decide = async (recommendation: Recommendation, decision: 'Accepted' | 'Rejected' | 'Modified') => {
    setBusy(recommendation.id);
    setError('');
    try {
      await api.decide(recommendation.id, decision, undefined, decision === 'Modified' ? modifiedTime : undefined);
      await refreshAnalysis();
      setModifyId(null);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'The decision could not be saved');
    } finally {
      setBusy(null);
    }
  };

  const ask = async () => {
    if (!question.trim()) return;
    setAsking(true);
    setError('');
    try {
      const result = await api.askTask(task.id, question.trim());
      setAnswer(`${result.text}\n\nExplanation source: ${result.source}`);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'The question could not be answered');
    } finally {
      setAsking(false);
    }
  };

  return (
    <Screen>
      <Eyebrow>Step 7 of 8 · {task.task_id}</Eyebrow>
      <View style={styles.titleRow}><View style={styles.titleWrap}><Title>{task.name}</Title></View><Badge level={task.level} /></View>
      <Card style={{ backgroundColor: palette.soft, borderColor: palette.strong }}>
        <Text style={[styles.score, { color: palette.strong }]}>{task.score}<Text style={styles.scoreUnit}> / 100</Text></Text>
        <Text style={styles.warning}>{task.warning}</Text>
      </Card>
      <SectionTitle>Task and resources</SectionTitle>
      <Card>
        <LabelValue label="Time" value={`${task.start_time.slice(0, 5)} · ${task.duration_minutes} minutes`} />
        <LabelValue label="Zone" value={task.zone} />
        <LabelValue label="Intensity" value={task.intensity} />
        <LabelValue label="Worker team" value={task.worker_team} />
        <LabelValue label="Equipment" value={task.equipment_required} />
        <LabelValue label="Vehicle" value={task.vehicle_required} />
        <LabelValue label="Deadline" value={new Date(task.deadline).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} />
        <LabelValue label="Movable" value={task.can_be_moved ? 'Yes' : 'No — fixed time'} />
      </Card>
      <SectionTitle>Hourly weather</SectionTitle>
      <Card>
        <View style={styles.weatherRow}>
          <Text style={styles.weatherBig}>{Math.round(task.weather.temperature_c)}°C</Text>
          <View style={styles.weatherDetails}>
            <Text style={styles.meta}>{Math.round(task.weather.humidity_pct)}% humidity</Text>
            <Text style={styles.meta}>{task.weather.wind_kph.toFixed(1)} km/h wind</Text>
            <Text style={styles.meta}>UV {task.weather.uv_index.toFixed(1)} · {task.weather.source}</Text>
          </View>
        </View>
      </Card>
      <SectionTitle>Authoritative score breakdown</SectionTitle>
      <Card>
        {Object.entries(task.score_breakdown).map(([key, value]) => (
          <View key={key} style={styles.breakdownRow}>
            <Text style={styles.breakdownLabel}>{key.replaceAll('_', ' ')}</Text>
            <Text style={[styles.breakdownValue, value < 0 && { color: colors.low }]}>{value > 0 ? '+' : ''}{value}</Text>
          </View>
        ))}
        <View style={styles.totalRow}><Text style={styles.totalLabel}>Concern score</Text><Text style={styles.totalValue}>{task.score}</Text></View>
      </Card>
      <Card>
        <Text style={styles.subheading}>Main verified reasons</Text>
        {task.main_reasons.map((reason) => <Text key={reason} style={styles.reason}>• {reason}</Text>)}
      </Card>
      <SectionTitle>Recommendations</SectionTitle>
      {!task.recommendations.length ? <Notice>No automatic recommendation is needed for this task.</Notice> : null}
      {task.recommendations.map((recommendation) => (
        <Card key={recommendation.id}>
          <View style={styles.titleRow}>
            <Text style={styles.recommendationType}>{recommendation.type.replaceAll('_', ' ')}</Text>
            <Text style={styles.decision}>{recommendation.supervisor_decision}</Text>
          </View>
          <View style={styles.changeRow}>
            <View><Text style={styles.changeLabel}>ORIGINAL</Text><Text style={styles.changeScore}>{recommendation.original_score}</Text></View>
            <Text style={styles.arrow}>→</Text>
            <View><Text style={styles.changeLabel}>REVISED</Text><Text style={[styles.changeScore, { color: recommendation.revised_score < recommendation.original_score ? colors.low : colors.ink }]}>{recommendation.revised_score}</Text></View>
          </View>
          {recommendation.recommended_time ? <LabelValue label="Time" value={new Date(recommendation.recommended_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} /> : null}
          {recommendation.recommended_zone ? <LabelValue label="Zone" value={recommendation.recommended_zone} /> : null}
          <Text style={styles.reason}>{recommendation.backend_reason}</Text>
          <Notice tone={recommendation.conflict_status.available ? 'info' : 'error'}>{recommendation.conflict_status.available ? 'Verified: resource, zone, deadline, fixed-time, and dependency checks passed.' : 'One or more hard constraints failed.'}</Notice>
          {recommendation.gemini_explanation ? <Text style={styles.explanation}>{recommendation.gemini_explanation}</Text> : null}
          {recommendation.supervisor_decision === 'Pending' ? (
            <>
              <View style={styles.actionRow}>
                <View style={styles.action}><Button label="Accept" busy={busy === recommendation.id} onPress={() => decide(recommendation, 'Accepted')} /></View>
                <View style={styles.action}><Button label="Reject" variant="danger" disabled={busy === recommendation.id} onPress={() => decide(recommendation, 'Rejected')} /></View>
              </View>
              <Button label="Modify proposed time" variant="ghost" onPress={() => { setModifyId(recommendation.id); setModifiedTime(recommendation.recommended_time ?? recommendation.original_time); }} />
              {modifyId === recommendation.id ? (
                <View style={styles.modifyBox}>
                  <Text style={styles.label}>Proposed ISO date/time</Text>
                  <TextInput value={modifiedTime} onChangeText={setModifiedTime} style={styles.input} autoCapitalize="none" />
                  <Button label="Check constraints and save modification" variant="secondary" busy={busy === recommendation.id} onPress={() => decide(recommendation, 'Modified')} />
                </View>
              ) : null}
            </>
          ) : null}
        </Card>
      ))}
      {error ? <Notice tone="error">{error}</Notice> : null}
      <SectionTitle>Ask about this result</SectionTitle>
      <Card>
        <TextInput value={question} onChangeText={setQuestion} style={[styles.input, styles.question]} multiline placeholder="Why is this task Critical? Why was 9:00 rejected?" placeholderTextColor={colors.muted} />
        <Button label="Explain verified result" variant="secondary" busy={asking} onPress={ask} />
        {answer ? <Notice>{answer}</Notice> : null}
      </Card>
      <Button label="View schedule comparison" onPress={() => navigation.navigate('ScheduleComparison')} />
    </Screen>
  );
}

const styles = StyleSheet.create({
  titleRow: { flexDirection: 'row', alignItems: 'flex-start', justifyContent: 'space-between', gap: spacing.sm },
  titleWrap: { flex: 1 },
  score: { fontSize: 46, fontWeight: '900' },
  scoreUnit: { color: colors.muted, fontSize: 14 },
  warning: { color: colors.ink, fontSize: 14, lineHeight: 21 },
  labelRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'flex-start', gap: spacing.md, paddingVertical: 4 },
  label: { color: colors.muted, fontSize: 12, fontWeight: '700' },
  value: { color: colors.ink, fontSize: 13, fontWeight: '700', textAlign: 'right', flex: 1 },
  weatherRow: { flexDirection: 'row', alignItems: 'center', gap: spacing.lg },
  weatherBig: { color: colors.accent, fontSize: 40, fontWeight: '800' },
  weatherDetails: { flex: 1, gap: 3 },
  meta: { color: colors.muted, fontSize: 13 },
  breakdownRow: { flexDirection: 'row', justifyContent: 'space-between', borderBottomColor: colors.border, borderBottomWidth: 1, paddingVertical: 8 },
  breakdownLabel: { color: colors.muted, textTransform: 'capitalize' },
  breakdownValue: { color: colors.ink, fontWeight: '900' },
  totalRow: { flexDirection: 'row', justifyContent: 'space-between', paddingTop: spacing.sm },
  totalLabel: { color: colors.ink, fontWeight: '900' },
  totalValue: { color: colors.ink, fontWeight: '900', fontSize: 20 },
  subheading: { color: colors.ink, fontWeight: '900' },
  reason: { color: colors.ink, lineHeight: 20, fontSize: 13 },
  recommendationType: { color: colors.primary, fontSize: 18, fontWeight: '900', textTransform: 'capitalize', flex: 1 },
  decision: { color: colors.muted, fontSize: 11, fontWeight: '800', backgroundColor: colors.canvas, paddingHorizontal: 9, paddingVertical: 5, borderRadius: 99, overflow: 'hidden' },
  changeRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-around', backgroundColor: colors.canvas, padding: spacing.sm, borderRadius: radius.sm },
  changeLabel: { color: colors.muted, fontSize: 10, fontWeight: '800' },
  changeScore: { color: colors.ink, fontSize: 30, fontWeight: '900', textAlign: 'center' },
  arrow: { color: colors.muted, fontSize: 24 },
  explanation: { color: colors.muted, fontStyle: 'italic', lineHeight: 20, fontSize: 13, borderLeftColor: colors.primarySoft, borderLeftWidth: 3, paddingLeft: spacing.sm },
  actionRow: { flexDirection: 'row', gap: spacing.sm },
  action: { flex: 1 },
  modifyBox: { gap: spacing.sm, backgroundColor: colors.canvas, padding: spacing.sm, borderRadius: radius.sm },
  input: { minHeight: 46, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.white, color: colors.ink, padding: spacing.sm, borderRadius: radius.sm },
  question: { minHeight: 84, textAlignVertical: 'top' },
});
