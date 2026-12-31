import React from "react";
import { UsageMeResponse } from "@/features/usage";

export interface ProfileQuotaSectionProps {
  usage: UsageMeResponse | null;
  loadingUsage: boolean;
}

export const ProfileQuotaSection: React.FC<ProfileQuotaSectionProps> = ({
  usage,
  loadingUsage,
}) => {
  const monthlyLimit = usage?.monthly_question_limit || 930;
  const monthlyUsed = usage?.questions_this_month || 0;
  const monthlyPct = Math.min(
    100,
    Math.round((monthlyUsed / Math.max(1, monthlyLimit)) * 100)
  );

  const dailyLimit = usage?.daily_question_limit || 30;
  const dailyUsed = usage?.questions_today || 0;
  const dailyPct = Math.min(
    100,
    Math.round((dailyUsed / Math.max(1, dailyLimit)) * 100)
  );

  const dailyFileLimit = usage?.daily_file_limit || 5;
  const dailyFilesUsed = usage?.files_today || 0;
  const dailyFilesPct = Math.min(
    100,
    Math.round((dailyFilesUsed / Math.max(1, dailyFileLimit)) * 100)
  );

  const dailyScrapeLimit = usage?.daily_scrape_limit || 3;
  const dailyScrapesUsed = usage?.scrapes_today || 0;
  const dailyScrapesPct = Math.min(
    100,
    Math.round((dailyScrapesUsed / Math.max(1, dailyScrapeLimit)) * 100)
  );

  return (
    <section
      className="profile-section"
      aria-labelledby="profile-usage-heading"
    >
      <h3 id="profile-usage-heading" className="profile-section__title">
        Monthly usage limit
      </h3>

      <div className="profile-quota-card">
        <div className="profile-quota-row">
          <span className="profile-quota-label">Monthly question quota</span>
          <span className="profile-quota-value">
            {loadingUsage ? "..." : `${monthlyUsed} / ${monthlyLimit}`}
          </span>
        </div>

        <div className="meter" aria-label="Monthly quota progress">
          <div
            className="meter__fill"
            data-level={monthlyPct >= 90 ? "high" : undefined}
            style={{ transform: `scaleX(${monthlyPct / 100})` }}
          />
        </div>
        <div className="profile-quota-meta">
          <span>{monthlyPct}% used this calendar month</span>
          <span>Resets on the 1st</span>
        </div>

        <div className="profile-divider" />

        <div className="profile-quota-row">
          <span className="profile-quota-label">Daily question quota</span>
          <span className="profile-quota-value">
            {loadingUsage ? "..." : `${dailyUsed} / ${dailyLimit}`}
          </span>
        </div>

        <div className="meter" aria-label="Daily quota progress">
          <div
            className="meter__fill"
            data-level={dailyPct >= 90 ? "high" : undefined}
            style={{ transform: `scaleX(${dailyPct / 100})` }}
          />
        </div>
        <div className="profile-quota-meta">
          <span>{dailyPct}% used today</span>
        </div>

        <div className="profile-divider" />

        <div className="profile-quota-row">
          <span className="profile-quota-label">Daily document uploads</span>
          <span className="profile-quota-value">
            {loadingUsage ? "..." : `${dailyFilesUsed} / ${dailyFileLimit}`}
          </span>
        </div>

        <div className="meter" aria-label="Daily document upload progress">
          <div
            className="meter__fill"
            data-level={dailyFilesPct >= 90 ? "high" : undefined}
            style={{ transform: `scaleX(${dailyFilesPct / 100})` }}
          />
        </div>
        <div className="profile-quota-meta">
          <span>{dailyFilesPct}% used today across all chats</span>
          <span>Max 20 MB per file</span>
        </div>

        <div className="profile-divider" />

        <div className="profile-quota-row">
          <span className="profile-quota-label">Daily website link scrapes</span>
          <span className="profile-quota-value">
            {loadingUsage ? "..." : `${dailyScrapesUsed} / ${dailyScrapeLimit}`}
          </span>
        </div>

        <div className="meter" aria-label="Daily link scrape progress">
          <div
            className="meter__fill"
            data-level={dailyScrapesPct >= 90 ? "high" : undefined}
            style={{ transform: `scaleX(${dailyScrapesPct / 100})` }}
          />
        </div>
        <div className="profile-quota-meta">
          <span>{dailyScrapesPct}% used today across all sessions</span>
          <span>Max 3 links per day</span>
        </div>
      </div>
    </section>
  );
};
