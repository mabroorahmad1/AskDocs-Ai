import { useCallback, useEffect, useState } from "react";
import { User, getMeApi, logoutApi, refreshTokenApi } from "./authApi";

export function useCurrentUser(): {
  user: User | null;
  loading: boolean;
  setUser: (user: User | null) => void;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
} {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const refresh = useCallback(async () => {
    try {
      const u = await getMeApi();
      setUser(u);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  // Proactive periodic JWT auto-refresh (every 10 minutes while tab is active)
  useEffect(() => {
    if (!user) return;

    const intervalId = window.setInterval(async () => {
      try {
        const refreshedUser = await refreshTokenApi();
        setUser(refreshedUser);
      } catch {
        // Token refresh failed or session ended
      }
    }, 10 * 60 * 1000);

    const handleVisibilityChange = async (): Promise<void> => {
      if (document.visibilityState === "visible") {
        try {
          const refreshedUser = await refreshTokenApi();
          setUser(refreshedUser);
        } catch {
          // Token refresh handled silently
        }
      }
    };

    document.addEventListener("visibilitychange", handleVisibilityChange);

    return () => {
      window.clearInterval(intervalId);
      document.removeEventListener("visibilitychange", handleVisibilityChange);
    };
  }, [user]);

  const logout = useCallback(async () => {
    try {
      await logoutApi();
    } finally {
      setUser(null);
    }
  }, []);

  return { user, loading, setUser, logout, refresh };
}
