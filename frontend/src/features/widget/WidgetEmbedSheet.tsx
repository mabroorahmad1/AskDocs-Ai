import React, { useEffect, useState } from "react";
import { Check, Code2, Copy, MessageSquare } from "lucide-react";
import { Sheet } from "@/shared/ui/Sheet";
import { Button } from "@/shared/ui/Button";
import { Session, generateWidgetTokenApi } from "@/features/sessions";
import { API_BASE } from "@/shared/lib/apiClient";

export interface WidgetEmbedSheetProps {
  open: boolean;
  session: Session | null;
  onClose: () => void;
  onToggleLivePreview: (token: string) => void;
  previewActive: boolean;
}

export const WidgetEmbedSheet: React.FC<WidgetEmbedSheetProps> = ({
  open,
  session,
  onClose,
  onToggleLivePreview,
  previewActive,
}) => {
  const [token, setToken] = useState<string>("");
  const [loadingToken, setLoadingToken] = useState<boolean>(false);
  const [tokenError, setTokenError] = useState<string | null>(null);
  const [copiedHtml, setCopiedHtml] = useState<boolean>(false);
  const [copiedNext, setCopiedNext] = useState<boolean>(false);
  const [copiedReact, setCopiedReact] = useState<boolean>(false);

  useEffect(() => {
    setTokenError(null);
    if (!open || !session) return;
    if (session.widget_public_token) {
      setToken(session.widget_public_token);
      return;
    }
    setToken("");
    setLoadingToken(true);
    let cancelled = false;
    generateWidgetTokenApi(session.id)
      .then((updated) => {
        if (!cancelled && updated.widget_public_token) {
          setToken(updated.widget_public_token);
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setTokenError(
            err instanceof Error ? err.message : "Failed to generate widget token"
          );
        }
      })
      .finally(() => {
        if (!cancelled) {
          setLoadingToken(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [open, session?.id, session?.widget_public_token]);

  if (!session) return null;

  const effectiveToken = token || session.widget_public_token || "";
  const displayToken = effectiveToken || (loadingToken ? "generating_token..." : "YOUR_WIDGET_TOKEN");
  const escapedTitle = session.title.replace(/"/g, "&quot;");
  const jsEscapedTitle = session.title.replace(/"/g, '\\"');
  const backendApiUrl = API_BASE || (typeof window !== "undefined" ? window.location.origin : "");
  const widgetScriptUrl = `${backendApiUrl}/widget.js`;

  const scriptSnippet = `<!-- AskDocs Knowledge Assistant Widget -->
<script
  src="${widgetScriptUrl}"
  data-widget-token="${displayToken}"
  data-api-url="${backendApiUrl}"
  data-title="${escapedTitle}"
  defer
></script>`;

  const nextSnippet = `"use client";

import Script from "next/script";

export function AskDocsWidget() {
  return (
    <Script
      src="${widgetScriptUrl}"
      data-widget-token="${displayToken}"
      data-api-url="${backendApiUrl}"
      data-title="${jsEscapedTitle}"
      strategy="lazyOnload"
    />
  );
}`;

  const reactSnippet = `"use client";

import { useEffect } from "react";

export function AskDocsWidget() {
  useEffect(() => {
    if (document.getElementById("askdocs-shadow-host")) return;
    const script = document.createElement("script");
    script.src = "${widgetScriptUrl}";
    script.setAttribute("data-widget-token", "${displayToken}");
    script.setAttribute("data-api-url", "${backendApiUrl}");
    script.setAttribute("data-title", "${jsEscapedTitle}");
    script.defer = true;
    document.body.appendChild(script);
  }, []);

  return null;
}`;

  const copyText = async (text: string, type: "html" | "next" | "react"): Promise<void> => {
    await navigator.clipboard.writeText(text);
    if (type === "html") {
      setCopiedHtml(true);
      setTimeout(() => setCopiedHtml(false), 2000);
    } else if (type === "next") {
      setCopiedNext(true);
      setTimeout(() => setCopiedNext(false), 2000);
    } else {
      setCopiedReact(true);
      setTimeout(() => setCopiedReact(false), 2000);
    }
  };

  return (
    <Sheet
      open={open}
      onClose={onClose}
      ariaLabel="Embed Open-Widget"
      title={
        <span className="widget-embed-sheet__title">
          <Code2 size={18} aria-hidden="true" className="widget-embed-sheet__title-icon" />
          <span>Website Open-Widget</span>
        </span>
      }
    >
      <div className="widget-embed-sheet">
        <p className="widget-embed-sheet__lead">
          Embed this session&apos;s knowledge base (PDFs, DOCX, Markdown, and scraped
          website links) onto any organization website using a Shadow-DOM isolated widget.
        </p>

        {tokenError && (
          <div className="alert alert--danger" role="alert">
            <span>{tokenError}</span>
          </div>
        )}

        <div className="widget-embed-sheet__preview-bar">
          <Button
            size="sm"
            variant={previewActive ? "secondary" : "primary"}
            disabled={!effectiveToken || loadingToken}
            onClick={() => onToggleLivePreview(effectiveToken)}
          >
            <MessageSquare size={14} aria-hidden="true" />
            <span>
              {previewActive ? "Hide Live Widget Preview" : "Test Live Widget Here"}
            </span>
          </Button>
          <span className="widget-embed-sheet__token-pill">
            Token: <code>{loadingToken ? "generating..." : effectiveToken}</code>
          </span>
        </div>

        <div className="widget-embed-sheet__section">
          <div className="widget-embed-sheet__section-head">
            <h4>1. Universal HTML Script Tag (WordPress, Webflow, Shopify, HTML)</h4>
            <button
              type="button"
              className="widget-embed-sheet__copy-btn"
              disabled={loadingToken || !effectiveToken}
              onClick={() => void copyText(scriptSnippet, "html")}
            >
              {copiedHtml ? (
                <Check size={13} aria-hidden="true" />
              ) : (
                <Copy size={13} aria-hidden="true" />
              )}
              <span>{copiedHtml ? "Copied" : "Copy"}</span>
            </button>
          </div>
          <pre className="message__code-block">
            <code>{scriptSnippet}</code>
          </pre>
        </div>

        <div className="widget-embed-sheet__section">
          <div className="widget-embed-sheet__section-head">
            <h4>2. Next.js Component (App Router & Pages Router)</h4>
            <button
              type="button"
              className="widget-embed-sheet__copy-btn"
              disabled={loadingToken || !effectiveToken}
              onClick={() => void copyText(nextSnippet, "next")}
            >
              {copiedNext ? (
                <Check size={13} aria-hidden="true" />
              ) : (
                <Copy size={13} aria-hidden="true" />
              )}
              <span>{copiedNext ? "Copied" : "Copy"}</span>
            </button>
          </div>
          <pre className="message__code-block">
            <code>{nextSnippet}</code>
          </pre>
        </div>

        <div className="widget-embed-sheet__section">
          <div className="widget-embed-sheet__section-head">
            <h4>3. React / Single Page App Component (Vite, CRA, Remix)</h4>
            <button
              type="button"
              className="widget-embed-sheet__copy-btn"
              disabled={loadingToken || !effectiveToken}
              onClick={() => void copyText(reactSnippet, "react")}
            >
              {copiedReact ? (
                <Check size={13} aria-hidden="true" />
              ) : (
                <Copy size={13} aria-hidden="true" />
              )}
              <span>{copiedReact ? "Copied" : "Copy"}</span>
            </button>
          </div>
          <pre className="message__code-block">
            <code>{reactSnippet}</code>
          </pre>
        </div>
      </div>
    </Sheet>
  );
};
