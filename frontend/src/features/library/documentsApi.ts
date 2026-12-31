import { apiRequest, apiUploadWithProgress } from "@/shared/lib/apiClient";

export interface DocumentItem {
  id: string;
  owner_id: string;
  session_id: string;
  title: string;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  page_count: number;
  char_count: number;
  chunks_total: number;
  status: "ready" | "failed" | "queued" | "processing";
  created_at: string;
}

export interface ChunkDetail {
  id: string;
  document_id: string;
  document_title: string;
  ordinal: number;
  text: string;
  page_start: number;
  page_end: number;
  char_start: number;
  char_end: number;
}

export interface PaginatedDocuments {
  items: DocumentItem[];
  total: number;
  page: number;
  limit: number;
  pages: number;
}

export async function uploadDocumentApi(
  file: File,
  onProgress?: (percent: number) => void,
  sessionId?: string | null
): Promise<DocumentItem> {
  const formData = new FormData();
  formData.append("file", file);

  return apiUploadWithProgress<DocumentItem>(
    "/api/v1/documents",
    formData,
    onProgress,
    sessionId
  );
}

export async function scrapeUrlApi(
  url: string,
  title?: string,
  sessionId?: string | null
): Promise<DocumentItem> {
  const customHeaders: Record<string, string> = {};
  if (sessionId) {
    customHeaders["X-Session-ID"] = sessionId;
  }
  return apiRequest<DocumentItem>("/api/v1/documents/scrape", {
    method: "POST",
    headers: customHeaders,
    body: JSON.stringify({ url, title: title || undefined }),
  });
}

export async function listDocumentsApi(): Promise<PaginatedDocuments> {
  return apiRequest<PaginatedDocuments>("/api/v1/documents?limit=100", {
    method: "GET",
  });
}

export async function deleteDocumentApi(documentId: string): Promise<void> {
  await apiRequest<void>(`/api/v1/documents/${documentId}`, {
    method: "DELETE",
  });
}

export async function getChunkSourceApi(
  documentId: string,
  chunkId: string
): Promise<ChunkDetail> {
  return apiRequest<ChunkDetail>(`/api/v1/documents/${documentId}/chunks/${chunkId}`, {
    method: "GET",
  });
}
