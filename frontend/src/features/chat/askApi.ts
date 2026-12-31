import {
  ApiError,
  apiRequest,
  getActiveSessionId,
  getApiCredentials,
  getApiUrl,
  getAuthToken,
} from "@/shared/lib/apiClient";

export interface Citation {
  number: number;
  document_id: string;
  document_title: string;
  chunk_id: string;
  page_start: number;
  page_end: number;
  quote: string;
}

export interface UsageStats {
  input_tokens: number;
  output_tokens: number;
  latency_ms: number;
}

export interface ContextWindowStats {
  turns_used: number;
  max_turns: number;
  chars_used: number;
  max_chars: number;
}

export interface AskResponse {
  message_id: string;
  user_message_id?: string;
  conversation_id: string;
  answerable: boolean;
  answer: string;
  citations: Citation[];
  usage: UsageStats;
  context_window?: ContextWindowStats | null;
}

export interface QuestionVersion {
  question: string;
  response: MessageItemData;
}

export interface MessageItemData {
  id: string;
  role: "user" | "assistant";
  content: string;
  answerable: boolean;
  citations: Citation[];
  created_at: string;
  versions?: QuestionVersion[];
  currentVersionIndex?: number;
  editCount?: number;
  context_turns_used?: number;
}

export interface Conversation {
  id: string;
  session_id: string;
  title: string;
  last_message_at: string;
  context_window?: ContextWindowStats | null;
}

export async function askQuestionApi(
  question: string,
  conversationId?: string,
  documentIds?: string[],
  editMessageId?: string
): Promise<AskResponse> {
  return apiRequest<AskResponse>("/api/v1/ask", {
    method: "POST",
    body: JSON.stringify({
      question,
      conversation_id: conversationId,
      document_ids: documentIds && documentIds.length > 0 ? documentIds : undefined,
      edit_message_id: editMessageId,
    }),
  });
}

export async function streamQuestionApi(
  question: string,
  onDelta: (delta: string) => void,
  conversationId?: string,
  documentIds?: string[],
  editMessageId?: string
): Promise<AskResponse> {
  const headers = new Headers({
    "Content-Type": "application/json",
    Accept: "text/event-stream",
  });
  const token = getAuthToken();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const activeSessionId = getActiveSessionId();
  if (activeSessionId) {
    headers.set("X-Session-ID", activeSessionId);
  }

  const response = await fetch(getApiUrl("/api/v1/ask/stream"), {
    method: "POST",
    headers,
    credentials: getApiCredentials(),
    body: JSON.stringify({
      question,
      conversation_id: conversationId,
      document_ids: documentIds && documentIds.length > 0 ? documentIds : undefined,
      edit_message_id: editMessageId,
    }),
  });

  if (!response.ok || !response.body) {
    let errData: { detail?: { code?: string; message?: string } } | null = null;
    try {
      errData = await response.json();
    } catch {
      errData = null;
    }
    throw new ApiError(
      response.status,
      errData?.detail?.code || "STREAM_ERROR",
      errData?.detail?.message || "Failed to stream answer"
    );
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let finalResponse: AskResponse | null = null;
  let receivedDeltas = false;

  const processBlock = (block: string): void => {
    const trimmed = block.trim();
    if (!trimmed.startsWith("data: ")) return;
    const jsonStr = trimmed.slice(6);
    try {
      const parsed = JSON.parse(jsonStr) as {
        type: string;
        text?: string;
        message?: string;
        response?: AskResponse;
      };
      if (parsed.type === "delta" && parsed.text) {
        receivedDeltas = true;
        onDelta(parsed.text);
      } else if (parsed.type === "done" && parsed.response) {
        finalResponse = parsed.response;
      } else if (parsed.type === "error") {
        throw new ApiError(500, "STREAM_ERROR", parsed.message || "Failed to generate answer");
      }
    } catch (err) {
      if (err instanceof ApiError) throw err;
      // Ignore malformed SSE frame
    }
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    const lines = buffer.split("\n\n");
    buffer = lines.pop() || "";

    for (const block of lines) {
      processBlock(block);
    }
  }

  // Flush any remaining block in buffer after stream ends
  if (buffer.trim()) {
    processBlock(buffer);
  }

  if (!finalResponse) {
    // If stream disconnected or closed without explicit 'done', recover persisted message from server
    try {
      const convs = await listConversationsApi();
      const targetConvId = conversationId || (convs.length > 0 ? convs[0].id : null);
      if (targetConvId) {
        const msgs = await getMessagesApi(targetConvId);
        const lastAssistant = [...msgs].reverse().find((m) => m.role === "assistant");
        if (lastAssistant && lastAssistant.content) {
          return {
            message_id: lastAssistant.id,
            conversation_id: targetConvId,
            answerable: lastAssistant.answerable,
            answer: lastAssistant.content,
            citations: lastAssistant.citations,
            usage: { input_tokens: 0, output_tokens: 0, latency_ms: 0 },
          };
        }
      }
    } catch {
      // Fallback
    }

    if (receivedDeltas) {
      throw new ApiError(500, "STREAM_INTERRUPTED", "Connection closed before answer completed");
    }
    return askQuestionApi(question, conversationId, documentIds);
  }

  return finalResponse;
}

export async function listConversationsApi(): Promise<Conversation[]> {
  return apiRequest<Conversation[]>("/api/v1/conversations", {
    method: "GET",
  });
}

export async function getMessagesApi(conversationId: string): Promise<MessageItemData[]> {
  return apiRequest<MessageItemData[]>(`/api/v1/conversations/${conversationId}`, {
    method: "GET",
  });
}
