import { useCallback, useEffect, useState } from "react";
import {
  DocumentItem,
  deleteDocumentApi,
  listDocumentsApi,
  scrapeUrlApi,
  uploadDocumentApi,
} from "./documentsApi";

export function useDocuments(sessionId: string | null): {
  documents: DocumentItem[];
  loading: boolean;
  uploading: boolean;
  scraping: boolean;
  uploadProgress: number;
  error: string | null;
  upload: (file: File) => Promise<DocumentItem>;
  scrapeUrl: (url: string) => Promise<DocumentItem>;
  remove: (documentId: string) => Promise<void>;
  refresh: () => Promise<void>;
} {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState<boolean>(false);
  const [uploading, setUploading] = useState<boolean>(false);
  const [scraping, setScraping] = useState<boolean>(false);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    if (!sessionId) {
      setDocuments([]);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await listDocumentsApi();
      setDocuments(res.items);
    } catch (err: unknown) {
      if (err instanceof Error) setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const hasProcessing = documents.some(
    (d) => d.status === "processing" || d.status === "queued"
  );

  useEffect(() => {
    if (!sessionId || !hasProcessing) return;

    const timer = setInterval(async () => {
      try {
        const res = await listDocumentsApi();
        setDocuments(res.items);
      } catch {
        // Ignore transient errors while polling indexing status
      }
    }, 2500);

    return () => clearInterval(timer);
  }, [sessionId, hasProcessing]);

  const upload = useCallback(async (file: File): Promise<DocumentItem> => {
    setUploading(true);
    setUploadProgress(0);
    setError(null);
    try {
      const doc = await uploadDocumentApi(file, (percent) => {
        setUploadProgress(percent);
      }, sessionId);
      setDocuments((prev) => [doc, ...prev.filter((d) => d.id !== doc.id)]);
      return doc;
    } catch (err: unknown) {
      // If connection dropped mid-response, check if backend already accepted the file
      try {
        const res = await listDocumentsApi();
        const found = res.items.find((d) => d.original_filename === file.name || d.title === file.name);
        if (found) {
          setDocuments(res.items);
          return found;
        }
      } catch {
        // Ignore fallback check error
      }
      const msg = err instanceof Error ? err.message : "Failed to upload document";
      setError(msg);
      throw err;
    } finally {
      setUploading(false);
      setUploadProgress(0);
    }
  }, []);

  const scrapeUrl = useCallback(async (url: string): Promise<DocumentItem> => {
    setScraping(true);
    setError(null);
    try {
      const doc = await scrapeUrlApi(url, undefined, sessionId);
      setDocuments((prev) => [doc, ...prev.filter((d) => d.id !== doc.id)]);
      return doc;
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to scrape web link";
      setError(msg);
      throw err;
    } finally {
      setScraping(false);
    }
  }, []);

  const remove = useCallback(async (documentId: string): Promise<void> => {
    await deleteDocumentApi(documentId);
    setDocuments((prev) => prev.filter((d) => d.id !== documentId));
  }, []);

  return {
    documents,
    loading,
    uploading,
    scraping,
    uploadProgress,
    error,
    upload,
    scrapeUrl,
    remove,
    refresh,
  };
}

