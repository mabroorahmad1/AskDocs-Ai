import React, { useEffect, useState } from "react";
import { Sheet } from "@/shared/ui/Sheet";
import { formatTime } from "@/shared/lib/formatters";
import {
  UsageMeResponse,
  UsageSummaryResponse,
  getAdminUsageSummaryApi,
  getMyUsageApi,
} from "./usageApi";

export interface UsagePanelProps {
  open: boolean;
  isAdmin: boolean;
  onClose: () => void;
}

export const UsagePanel: React.FC<UsagePanelProps> = ({
  open,
  isAdmin,
  onClose,
}) => {
  const [usage, setUsage] = useState<UsageMeResponse | null>(null);
  const [adminSummary, setAdminSummary] = useState<UsageSummaryResponse | null>(
    null
  );
  const [loading, setLoading] = useState<boolean>(false);

  useEffect(() => {
    if (!open) return;
    setLoading(true);
    Promise.all([
      getMyUsageApi().catch(() => null),
      isAdmin
        ? getAdminUsageSummaryApi().catch(() => null)
        : Promise.resolve(null),
    ])
      .then(([meData, summaryData]) => {
        setUsage(meData);
        setAdminSummary(summaryData);
      })
      .finally(() => setLoading(false));
  }, [open, isAdmin]);

  const dailyPct = usage
    ? Math.min(
        100,
        Math.round(
          (usage.questions_today / Math.max(1, usage.daily_question_limit)) * 100
        )
      )
    : 0;

  return (
    <Sheet open={open} onClose={onClose} title="Usage and limits">
      {loading && !usage ? (
        <div className="message__pending" role="status">
          <span>Loading usage metrics...</span>
          <div className="progress-line" aria-hidden="true">
            <div className="progress-line__bar" />
          </div>
        </div>
      ) : usage ? (
        <div className="usage">
          <section className="usage__quota-card">
            <div className="usage__headline">
              <div className="usage__big-number">
                {usage.questions_today}{" "}
                <span>/ {usage.daily_question_limit} questions today</span>
              </div>
              <span className="usage__muted">{usage.day}</span>
            </div>

            <div className="meter" aria-hidden="true">
              <div
                className="meter__fill"
                data-level={dailyPct >= 90 ? "high" : undefined}
                style={{ transform: `scaleX(${dailyPct / 100})` }}
              />
            </div>

            <p className="usage__muted">
              {usage.files_today || 0} / {usage.daily_file_limit || 5} files uploaded today (max 20 MB) &bull;{" "}
              {usage.scrapes_today || 0} / {usage.daily_scrape_limit || 3} website links scraped today
            </p>
          </section>

          <section className="usage__section">
            <h3 className="usage__section-title">Token consumption today</h3>
            <div className="stat-grid">
              <div className="stat">
                <span className="stat__label">LLM input / output</span>
                <span className="stat__value">
                  {usage.input_tokens_today.toLocaleString()} /{" "}
                  {usage.output_tokens_today.toLocaleString()}
                </span>
              </div>
              <div className="stat">
                <span className="stat__label">In-process FastEmbed</span>
                <span className="stat__value">
                  {usage.embedding_tokens_today.toLocaleString()}
                </span>
              </div>
            </div>
          </section>

          {isAdmin && adminSummary && (
            <section className="usage__section">
              <h3 className="usage__section-title">
                Workspace aggregate (metadata only)
              </h3>
              <div className="stat-grid stat-grid--four">
                <div className="stat">
                  <span className="stat__label">Active users</span>
                  <span className="stat__value">
                    {adminSummary.active_users_today}
                  </span>
                </div>
                <div className="stat">
                  <span className="stat__label">Total questions</span>
                  <span className="stat__value">
                    {adminSummary.total_questions_today}
                  </span>
                </div>
                <div className="stat">
                  <span className="stat__label">Total LLM tokens</span>
                  <span className="stat__value">
                    {(
                      adminSummary.total_input_tokens_today +
                      adminSummary.total_output_tokens_today
                    ).toLocaleString()}
                  </span>
                </div>
                <div className="stat">
                  <span className="stat__label">Embedding tokens</span>
                  <span className="stat__value">
                    {adminSummary.total_embedding_tokens_today.toLocaleString()}
                  </span>
                </div>
              </div>
            </section>
          )}

          <section className="usage__section">
            <h3 className="usage__section-title">Recent activity</h3>
            {usage.recent_events.length === 0 ? (
              <p className="usage__muted">No metered events recorded today.</p>
            ) : (
              <ul className="activity-list" role="list">
                {usage.recent_events.map((ev) => (
                  <li key={ev.id} className="activity-row">
                    <div>
                      <div className="activity-row__kind">
                        {ev.kind === "generation"
                          ? "Answer generation"
                          : "Vector embedding"}
                      </div>
                      <div className="activity-row__model">{ev.model}</div>
                    </div>
                    <div className="activity-row__numbers">
                      <div>
                        {(ev.input_tokens + ev.output_tokens).toLocaleString()}{" "}
                        tok · {ev.latency_ms} ms
                      </div>
                      <div className="activity-row__time">
                        {formatTime(ev.created_at)}
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      ) : (
        <p className="usage__muted">Usage metrics unavailable.</p>
      )}
    </Sheet>
  );
};
