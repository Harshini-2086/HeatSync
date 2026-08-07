import React, { createContext, useCallback, useContext, useMemo, useState } from 'react';
import { api } from '../api';
import type { ScheduleAnalysis, Worksite } from '../types';

type AppContextValue = {
  worksite: Worksite | null;
  scheduleId: number | null;
  analysis: ScheduleAnalysis | null;
  loading: boolean;
  setWorksite: (worksite: Worksite) => void;
  setScheduleId: (id: number) => void;
  refreshAnalysis: (id?: number) => Promise<ScheduleAnalysis>;
};

const AppContext = createContext<AppContextValue | undefined>(undefined);

export function AppProvider({ children }: React.PropsWithChildren) {
  const [worksite, setWorksite] = useState<Worksite | null>(null);
  const [scheduleId, setScheduleId] = useState<number | null>(null);
  const [analysis, setAnalysis] = useState<ScheduleAnalysis | null>(null);
  const [loading, setLoading] = useState(false);

  const refreshAnalysis = useCallback(async (id?: number) => {
    const target = id ?? scheduleId;
    if (!target) throw new Error('No schedule has been selected');
    setLoading(true);
    try {
      const result = await api.getAnalysis(target);
      setAnalysis(result);
      setScheduleId(target);
      setWorksite(result.worksite);
      return result;
    } finally {
      setLoading(false);
    }
  }, [scheduleId]);

  const value = useMemo(
    () => ({ worksite, scheduleId, analysis, loading, setWorksite, setScheduleId, refreshAnalysis }),
    [worksite, scheduleId, analysis, loading, refreshAnalysis],
  );
  return <AppContext.Provider value={value}>{children}</AppContext.Provider>;
}

export function useApp() {
  const context = useContext(AppContext);
  if (!context) throw new Error('useApp must be used inside AppProvider');
  return context;
}

