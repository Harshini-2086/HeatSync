import type { Recommendation, ScheduleAnalysis, ValidationResult, Worksite } from './types';

export const API_BASE = process.env.EXPO_PUBLIC_API_URL ?? 'http://10.0.2.2:8000/api/v1';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, init);
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      message = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail ?? body);
    } catch {
      // Retain the status-based message when the response is not JSON.
    }
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

export const api = {
  listWorksites: () => request<Worksite[]>('/worksites'),
  createWorksite: (payload: Omit<Worksite, 'id'>) =>
    request<Worksite>('/worksites', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  useSampleData: () => request<{ schedule_id: number }>('/sample/bootstrap', { method: 'POST' }),
  listSchedules: () => request<Array<{ id: number; date: string; filename: string; status: string }>>('/schedules'),
  getAnalysis: (scheduleId: number) => request<ScheduleAnalysis>(`/schedules/${scheduleId}/analysis`),
  validateSchedule: (worksiteId: number, asset: { uri: string; name: string; mimeType?: string }) => {
    const data = new FormData();
    data.append('worksite_id', String(worksiteId));
    data.append('file', {
      uri: asset.uri,
      name: asset.name,
      type: asset.mimeType ?? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    } as unknown as Blob);
    return request<ValidationResult>('/schedules/validate', { method: 'POST', body: data });
  },
  uploadSchedule: (worksiteId: number, asset: { uri: string; name: string; mimeType?: string }) => {
    const data = new FormData();
    data.append('worksite_id', String(worksiteId));
    data.append('use_sample_weather', 'false');
    data.append('file', {
      uri: asset.uri,
      name: asset.name,
      type: asset.mimeType ?? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    } as unknown as Blob);
    return request<{ schedule_id: number; weather_source: string }>('/schedules/upload', { method: 'POST', body: data });
  },
  decide: (recommendationId: number, decision: 'Accepted' | 'Rejected' | 'Modified', note?: string, modifiedTime?: string) =>
    request<Recommendation>(`/recommendations/${recommendationId}/decision`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ decision, note: note || null, modified_time: modifiedTime || null }),
    }),
  askTask: (taskId: number, question: string) =>
    request<{ text: string; source: 'Gemini' | 'Template' }>(`/tasks/${taskId}/questions?question=${encodeURIComponent(question)}`, { method: 'POST' }),
};
