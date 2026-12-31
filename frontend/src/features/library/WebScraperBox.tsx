import React, { useState } from "react";
import { Globe, Loader2 } from "lucide-react";

export interface WebScraperBoxProps {
  onScrape: (url: string) => Promise<void>;
  scraping: boolean;
}

export const WebScraperBox: React.FC<WebScraperBoxProps> = ({
  onScrape,
  scraping,
}) => {
  const [url, setUrl] = useState("");

  const handleSubmit = async (e: React.FormEvent): Promise<void> => {
    e.preventDefault();
    let trimmed = url.trim();
    if (!trimmed || scraping) return;
    if (!/^[a-zA-Z][a-zA-Z0-9+.-]*:\/\//.test(trimmed)) {
      trimmed = `https://${trimmed}`;
    }
    try {
      await onScrape(trimmed);
      setUrl("");
    } catch {
      // Error is handled by useDocuments hook
    }
  };

  return (
    <form className="web-scraper-box" onSubmit={(e) => void handleSubmit(e)}>
      <div className="web-scraper-box__input-wrap">
        <Globe
          size={14}
          className="web-scraper-box__icon"
          aria-hidden="true"
        />
        <input
          type="text"
          inputMode="url"
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          disabled={scraping}
          placeholder="Scrape website or Next.js/React URL..."
          aria-label="Website URL to scrape"
          className="web-scraper-box__input"
        />
      </div>
      <button
        type="submit"
        disabled={!url.trim() || scraping}
        aria-busy={scraping}
        className="web-scraper-box__btn"
      >
        {scraping ? (
          <>
            <Loader2 size={13} className="button__spinner" aria-hidden="true" />
            <span>Scraping...</span>
          </>
        ) : (
          <span>Add Link</span>
        )}
      </button>
    </form>
  );
};
