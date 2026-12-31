import { useCallback, useEffect, useRef, useState } from "react";
import { setActiveSessionId } from "@/shared/lib/apiClient";
import {
  Session,
  createSessionApi,
  deleteSessionApi,
  listSessionsApi,
  updateSessionApi,
} from "./sessionsApi";

function sortSessions(items: Session[]): Session[] {
  return [...items].sort((a, b) => {
    const aPinned = a.is_pinned ? 1 : 0;
    const bPinned = b.is_pinned ? 1 : 0;
    if (aPinned !== bPinned) {
      return bPinned - aPinned;
    }
    if (a.is_pinned && b.is_pinned) {
      const aPinTime = a.pinned_at ? new Date(a.pinned_at).getTime() : 0;
      const bPinTime = b.pinned_at ? new Date(b.pinned_at).getTime() : 0;
      if (aPinTime !== bPinTime) {
        return bPinTime - aPinTime;
      }
    }
    const aTime = new Date(a.last_activity_at).getTime();
    const bTime = new Date(b.last_activity_at).getTime();
    return bTime - aTime;
  });
}

export function useSessions(): {
  sessions: Session[];
  activeSession: Session | null;
  loading: boolean;
  createSession: (title: string) => Promise<Session>;
  selectSession: (session: Session | null) => void;
  renameSession: (sessionId: string, title: string) => Promise<Session>;
  togglePinSession: (sessionId: string) => Promise<Session>;
  deleteSession: (sessionId: string) => Promise<void>;
  refresh: () => Promise<void>;
} {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [activeSession, setActiveSession] = useState<Session | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const initializedRef = useRef<boolean>(false);

  const refresh = useCallback(async () => {
    try {
      const res = await listSessionsApi();
      setSessions(res.items);
      if (!initializedRef.current) {
        initializedRef.current = true;
        if (res.items.length > 0) {
          setActiveSession(res.items[0]);
          setActiveSessionId(res.items[0].id);
        } else {
          setActiveSession(null);
          setActiveSessionId(null);
        }
      } else if (activeSession && !res.items.some((item) => item.id === activeSession.id)) {
        setActiveSession(null);
        setActiveSessionId(null);
      }
    } catch {
      setSessions([]);
    } finally {
      setLoading(false);
    }
  }, [activeSession]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const selectSession = useCallback((session: Session | null) => {
    setActiveSession(session);
    setActiveSessionId(session ? session.id : null);
  }, []);

  const createSession = useCallback(async (title: string): Promise<Session> => {
    const s = await createSessionApi(title);
    setSessions((prev) => sortSessions([s, ...prev]));
    setActiveSession(s);
    setActiveSessionId(s.id);
    return s;
  }, []);

  const renameSession = useCallback(
    async (sessionId: string, title: string): Promise<Session> => {
      const updated = await updateSessionApi(sessionId, { title });
      setSessions((prev) =>
        sortSessions(prev.map((s) => (s.id === sessionId ? updated : s)))
      );
      setActiveSession((prev) => (prev?.id === sessionId ? updated : prev));
      return updated;
    },
    []
  );

  const togglePinSession = useCallback(
    async (sessionId: string): Promise<Session> => {
      const target =
        sessions.find((s) => s.id === sessionId) ||
        (activeSession?.id === sessionId ? activeSession : null);
      const nextPinned = !target?.is_pinned;
      const updated = await updateSessionApi(sessionId, {
        is_pinned: nextPinned,
      });
      setSessions((prev) =>
        sortSessions(prev.map((s) => (s.id === sessionId ? updated : s)))
      );
      setActiveSession((prev) => (prev?.id === sessionId ? updated : prev));
      return updated;
    },
    [sessions, activeSession]
  );

  const deleteSession = useCallback(async (sessionId: string): Promise<void> => {
    await deleteSessionApi(sessionId);
    setSessions((prev) => prev.filter((s) => s.id !== sessionId));
    if (activeSession?.id === sessionId) {
      setActiveSession(null);
      setActiveSessionId(null);
      await refresh();
    }
  }, [activeSession, refresh]);

  return {
    sessions,
    activeSession,
    loading,
    createSession,
    selectSession,
    renameSession,
    togglePinSession,
    deleteSession,
    refresh,
  };
}

