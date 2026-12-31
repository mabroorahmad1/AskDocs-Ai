import React, { useEffect, useRef, useState } from "react";
import { Loader2, Upload } from "lucide-react";

export interface UploadDropzoneProps {
  onUpload: (file: File) => Promise<void>;
  uploading: boolean;
  uploadProgress?: number;
}

export const UploadDropzone: React.FC<UploadDropzoneProps> = ({
  onUpload,
  uploading,
  uploadProgress = 0,
}) => {
  const [isDragOver, setIsDragOver] = useState(false);
  const [fileName, setFileName] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!uploading) {
      setFileName(null);
    }
  }, [uploading]);

  const handleDragOver = (e: React.DragEvent): void => {
    e.preventDefault();
    setIsDragOver(true);
  };

  const handleDragLeave = (): void => {
    setIsDragOver(false);
  };

  const processFile = async (file: File): Promise<void> => {
    setFileName(file.name);
    try {
      await onUpload(file);
    } catch {
      // Error handling is managed in parent hook
    }
  };

  const handleDrop = async (e: React.DragEvent): Promise<void> => {
    e.preventDefault();
    setIsDragOver(false);
    if (uploading) return;

    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      const file = e.dataTransfer.files[0];
      await processFile(file);
    }
  };

  const handleChange = async (
    e: React.ChangeEvent<HTMLInputElement>
  ): Promise<void> => {
    if (uploading) return;
    if (e.target.files && e.target.files.length > 0) {
      const file = e.target.files[0];
      await processFile(file);
      e.target.value = "";
    }
  };

  return (
    <>
      <input
        ref={inputRef}
        type="file"
        accept=".pdf,.docx,.txt,.md,text/plain,text/markdown,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        onChange={handleChange}
        hidden
      />
      <button
        type="button"
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
        onClick={() => inputRef.current?.click()}
        disabled={uploading}
        data-drag-over={isDragOver ? "true" : undefined}
        aria-busy={uploading || undefined}
        className="dropzone"
      >
        <span className="dropzone__icon" aria-hidden="true">
          {uploading ? (
            <Loader2 size={16} className="button__spinner" />
          ) : (
            <Upload size={16} />
          )}
        </span>
        <span className="dropzone__text">
          <div className="dropzone__header">
            <span className="dropzone__primary">
              {uploading
                ? uploadProgress < 100
                  ? "Uploading document..."
                  : "Indexing in memory..."
                : "Upload PDF, DOCX, TXT, or MD"}
            </span>
            {uploading && (
              <span className="dropzone__badge" aria-live="polite">
                {uploadProgress}%
              </span>
            )}
          </div>
          <span className="dropzone__secondary">
            {uploading
              ? fileName
                ? fileName
                : uploadProgress < 100
                  ? "Transferring to memory..."
                  : "Parsing & vectorizing in memory..."
              : "Up to 20 MB"}
          </span>
          {uploading && (
            <div
              className="dropzone__progress-track"
              role="progressbar"
              aria-valuenow={uploadProgress}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label="Upload progress"
            >
              <div
                className={`dropzone__progress-fill ${uploadProgress === 100
                  ? "dropzone__progress-fill--processing"
                  : ""
                  }`}
                style={{ width: `${Math.max(4, uploadProgress)}%` }}
              />
            </div>
          )}
        </span>
      </button>
    </>
  );
};
