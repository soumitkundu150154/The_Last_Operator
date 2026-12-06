import { useCallback, useEffect, useState } from 'react';
import { api } from '../services/api';
import type { DashboardStats, HealthStatus } from '../types/benchmark';

export function useDashboardData() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setError(null);
      const [statsRes, healthRes] = await Promise.all([
        api.getDashboardStats(),
        api.getHealth(),
      ]);
      setStats(statsRes);
      setHealth(healthRes);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to connect to API');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  return { stats, health, loading, error, refresh };
}
