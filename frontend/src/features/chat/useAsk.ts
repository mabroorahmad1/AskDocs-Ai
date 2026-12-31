import { useCallback, useEffect, useState } from "react";
import {
  AskResponse,
  ContextWindowStats,
  MessageItemData,
  getMessagesApi,
  listConversationsApi,
  streamQuestionApi,
} from "./askApi";

const DEFAULT_CONTEXT_WINDOW: ContextWindowStats = {
  turns_used: 0,
  max_turns: 6,
  chars_used: 0,
  max_chars: 4000,
};

function computeClientContextWindow(
  msgs: MessageItemData[]
): ContextWindowStats {
  const maxTurns = 6;
  const maxChars = 4000;
  let turnsUsed = 0;
  let charsUsed = 0;

  for (let i = msgs.length - 1; i >= 0; i -= 1) {
    if (turnsUsed >= maxTurns) break;
    const text = (msgs[i].content || "").trim();
    if (!text) continue;
    const remaining = maxChars - charsUsed;
    if (remaining <= 0) break;
    const sliceLen = Math.min(text.length, remaining);
    if (sliceLen < 100 && text.length > remaining) break;
    turnsUsed += 1;
    charsUsed += sliceLen;
  }

  return {
    turns_used: turnsUsed,
    max_turns: maxTurns,
    chars_used: charsUsed,
    max_chars: maxChars,
  };
}

export function useAsk(sessionId: string | null): {
  messages: MessageItemData[];
  loading: boolean;
  statusText: string;
  contextWindow: ContextWindowStats;
  ask: (question: string, documentIds?: string[]) => Promise<AskResponse>;
  editLastQuestion: (newQuestion: string, documentIds?: string[]) => Promise<AskResponse>;
  switchQuestionVersion: (userMsgId: string, versionIndex: number) => void;
  clearThread: () => void;
} {
  const [messages, setMessages] = useState<MessageItemData[]>([]);
  const [activeConvId, setActiveConvId] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [statusText, setStatusText] = useState<string>("");
  const [contextWindow, setContextWindow] = useState<ContextWindowStats>(
    DEFAULT_CONTEXT_WINDOW
  );

  useEffect(() => {
    setMessages([]);
    setActiveConvId(null);
    setContextWindow(DEFAULT_CONTEXT_WINDOW);
    if (!sessionId) return;

    listConversationsApi()
      .then((convs) => {
        if (convs.length > 0) {
          const firstConv = convs[0];
          setActiveConvId(firstConv.id);
          if (firstConv.context_window) {
            setContextWindow(firstConv.context_window);
          }
          getMessagesApi(firstConv.id)
            .then((data) => {
              const mapped = data.map((m) => {
                if (m.versions && m.versions.length > 0) {
                  return {
                    ...m,
                    currentVersionIndex: m.versions.length - 1,
                  };
                }
                return m;
              });
              setMessages(mapped);
              if (
                !firstConv.context_window ||
                firstConv.context_window.turns_used === 0
              ) {
                setContextWindow(computeClientContextWindow(mapped));
              }
            })
            .catch(() => setMessages([]));
        }
      })
      .catch(() => {});
  }, [sessionId]);

  const ask = useCallback(
    async (question: string, documentIds?: string[]): Promise<AskResponse> => {
      setLoading(true);
      setStatusText("Searching documents");

      const tempUserMsgId = `user-${Date.now()}`;
      const tempAssistantMsgId = `assistant-stream-${Date.now()}`;

      const tempUserMsg: MessageItemData = {
        id: tempUserMsgId,
        role: "user",
        content: question,
        answerable: true,
        citations: [],
        created_at: new Date().toISOString(),
        versions: [],
        editCount: 0,
        currentVersionIndex: 0,
      };

      const streamingAssistantMsg: MessageItemData = {
        id: tempAssistantMsgId,
        role: "assistant",
        content: "",
        answerable: true,
        citations: [],
        created_at: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, tempUserMsg, streamingAssistantMsg]);

      try {
        setStatusText("Writing answer");
        const resp = await streamQuestionApi(
          question,
          (delta) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantMsgId
                  ? { ...m, content: m.content + delta }
                  : m
              )
            );
          },
          activeConvId || undefined,
          documentIds
        );

        setActiveConvId(resp.conversation_id);
        if (resp.context_window) {
          setContextWindow(resp.context_window);
        }

        const finalAssistantMsg: MessageItemData = {
          id: resp.message_id,
          role: "assistant",
          content: resp.answer,
          answerable: resp.answerable,
          citations: resp.citations,
          created_at: new Date().toISOString(),
        };

        setMessages((prev) => {
          const updated = prev.map((m) => {
            if (m.id === tempUserMsgId) {
              const v0 = { question, response: finalAssistantMsg };
              return {
                ...m,
                id: resp.user_message_id || m.id,
                versions: [v0],
                currentVersionIndex: 0,
                editCount: 0,
              };
            }
            if (m.id === tempAssistantMsgId) {
              return finalAssistantMsg;
            }
            return m;
          });
          if (!resp.context_window) {
            setContextWindow(computeClientContextWindow(updated));
          }
          return updated;
        });
        return resp;
      } catch (err: unknown) {
        let recovered = false;
        try {
          if (activeConvId) {
            const msgs = await getMessagesApi(activeConvId);
            const lastAssistant = [...msgs].reverse().find((m) => m.role === "assistant");
            if (lastAssistant && lastAssistant.content) {
              setMessages((prev) =>
                prev.map((m) => (m.id === tempAssistantMsgId ? lastAssistant : m))
              );
              recovered = true;
            }
          }
        } catch {
          // ignore
        }

        if (!recovered) {
          const errMessage =
            err instanceof Error && err.message
              ? err.message
              : "Rate limit reached or service temporarily unavailable. Please try again.";
          const errorMsg: MessageItemData = {
            id: tempAssistantMsgId,
            role: "assistant",
            content: errMessage,
            answerable: false,
            citations: [],
            created_at: new Date().toISOString(),
          };
          setMessages((prev) =>
            prev.map((m) => (m.id === tempAssistantMsgId ? errorMsg : m))
          );
        }
        throw err;
      } finally {
        setLoading(false);
        setStatusText("");
      }
    },
    [activeConvId]
  );

  const editLastQuestion = useCallback(
    async (
      newQuestion: string,
      documentIds?: string[]
    ): Promise<AskResponse> => {
      const lastUserIdx = messages.map((m) => m.role).lastIndexOf("user");
      if (lastUserIdx === -1) {
        return ask(newQuestion, documentIds);
      }

      const targetUserMsg = messages[lastUserIdx];
      const existingAssistantIdx = messages.findIndex(
        (m, idx) => idx > lastUserIdx && m.role === "assistant"
      );
      const existingAssistantMsg =
        existingAssistantIdx !== -1 ? messages[existingAssistantIdx] : null;
      const targetAssistantId =
        existingAssistantMsg?.id || `assistant-edit-${Date.now()}`;
      const isMongoObjectId = /^[a-f\d]{24}$/i.test(targetUserMsg.id);
      const editMessageId = isMongoObjectId ? targetUserMsg.id : undefined;

      setLoading(true);
      setStatusText("Searching documents");

      // Overwrite the current prompt and paired response in place without duplicating the prompt
      setMessages((prev) => {
        const next = [...prev];
        const uIdx = next.findIndex((m) => m.id === targetUserMsg.id);
        if (uIdx !== -1) {
          next[uIdx] = {
            ...next[uIdx],
            content: newQuestion,
          };
        }
        const aIdx = next.findIndex(
          (m, idx) => idx > uIdx && m.role === "assistant"
        );
        const streamingPlaceholder: MessageItemData = {
          id: targetAssistantId,
          role: "assistant",
          content: "",
          answerable: true,
          citations: [],
          created_at: new Date().toISOString(),
        };
        if (aIdx !== -1) {
          next[aIdx] = streamingPlaceholder;
        } else {
          next.push(streamingPlaceholder);
        }
        return next;
      });

      try {
        setStatusText("Writing answer");
        const resp = await streamQuestionApi(
          newQuestion,
          (delta) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === targetAssistantId
                  ? { ...m, content: m.content + delta }
                  : m
              )
            );
          },
          activeConvId || undefined,
          documentIds,
          editMessageId
        );

        setActiveConvId(resp.conversation_id);
        if (resp.context_window) {
          setContextWindow(resp.context_window);
        }

        const finalAssistantMsg: MessageItemData = {
          id: resp.message_id,
          role: "assistant",
          content: resp.answer,
          answerable: resp.answerable,
          citations: resp.citations,
          created_at: new Date().toISOString(),
        };

        setMessages((prev) => {
          const updated = prev.map((m) => {
            if (m.id === targetUserMsg.id) {
              const existingVersions =
                m.versions && m.versions.length > 0
                  ? [...m.versions]
                  : existingAssistantMsg
                    ? [{ question: targetUserMsg.content, response: existingAssistantMsg }]
                    : [];
              existingVersions.push({
                question: newQuestion,
                response: finalAssistantMsg,
              });
              return {
                ...m,
                id: resp.user_message_id || m.id,
                content: newQuestion,
                versions: existingVersions,
                currentVersionIndex: existingVersions.length - 1,
                editCount: (m.editCount || 0) + 1,
              };
            }
            if (m.id === targetAssistantId) {
              return finalAssistantMsg;
            }
            return m;
          });
          if (!resp.context_window) {
            setContextWindow(computeClientContextWindow(updated));
          }
          return updated;
        });
        return resp;
      } catch (err: unknown) {
        const errMessage =
          err instanceof Error && err.message
            ? err.message
            : "Rate limit reached or service temporarily unavailable. Please try again.";
        setMessages((prev) =>
          prev.map((m) =>
            m.id === targetAssistantId
              ? {
                  ...m,
                  content: errMessage,
                  answerable: false,
                  citations: [],
                }
              : m
          )
        );
        throw err;
      } finally {
        setLoading(false);
        setStatusText("");
      }
    },
    [activeConvId, ask, messages]
  );

  const switchQuestionVersion = useCallback(
    (userMsgId: string, versionIndex: number) => {
      setMessages((prev) => {
        const userIdx = prev.findIndex((m) => m.id === userMsgId);
        if (userIdx === -1) return prev;
        const userMsg = prev[userIdx];
        if (!userMsg.versions || !userMsg.versions[versionIndex]) return prev;

        const targetVersion = userMsg.versions[versionIndex];
        const next = [...prev];

        next[userIdx] = {
          ...userMsg,
          content: targetVersion.question,
          currentVersionIndex: versionIndex,
        };

        const assistantIdx = next.findIndex(
          (m, idx) => idx > userIdx && m.role === "assistant"
        );
        if (assistantIdx !== -1 && targetVersion.response) {
          next[assistantIdx] = {
            ...next[assistantIdx],
            content: targetVersion.response.content,
            citations: targetVersion.response.citations || [],
            answerable: targetVersion.response.answerable,
          };
        }
        return next;
      });
    },
    []
  );

  const clearThread = useCallback(() => {
    setMessages([]);
    setActiveConvId(null);
    setContextWindow(DEFAULT_CONTEXT_WINDOW);
  }, []);

  return {
    messages,
    loading,
    statusText,
    contextWindow,
    ask,
    editLastQuestion,
    switchQuestionVersion,
    clearThread,
  };
}
