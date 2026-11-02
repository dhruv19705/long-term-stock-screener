import { useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchSentiment, type Sentiment } from "../api/client";

type Props = {
  ticker: string;
  initial?: Sentiment | null;
};

const LABEL_STYLE: Record<string, string> = {
  Positive: "bg-emerald-50 text-emerald-800 ring-emerald-200",
  Negative: "bg-rose-50 text-rose-800 ring-rose-200",
  Neutral: "bg-slate-50 text-slate-700 ring-slate-200",
  "No news": "bg-slate-50 text-slate-500 ring-slate-200",
};

function scoreTone(s: number): string {
  if (s >= 0.15) return "text-emerald-700";
  if (s <= -0.15) return "text-rose-700";
  return "text-slate-500";
}

function fmtDate(iso?: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "" : d.toLocaleDateString("en-IN", { day: "numeric", month: "short" });
}

export function SentimentLabel({ label }: { label?: string | null }) {
  const l = label || "No news";
  return (
    <span className={`inline-flex rounded-full px-2 py-0.5 text-xs font-medium ring-1 ${LABEL_STYLE[l] ?? LABEL_STYLE.Neutral}`}>
      {l}
    </span>
  );
}

export function SentimentCard({ ticker, initial }: Props) {
  const qc = useQueryClient();
  const { data, isFetching, error } = useQuery({
    queryKey: ["sentiment", ticker],
    queryFn: () => fetchSentiment(ticker),
    enabled: !!ticker,
    initialData: initial ?? undefined,
    staleTime: 30 * 60 * 1000,
  });

  const refresh = async () => {
    const fresh = await fetchSentiment(ticker, true);
    qc.setQueryData(["sentiment", ticker], fresh);
  };

  const s = data?.shrunk ?? null;
  const pct = s == null ? 50 : Math.round((s + 1) * 50);

  return (
    <div className="mt-8 rounded-2xl bg-white/95 p-5 shadow-sm ring-1 ring-slate-200/60">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <h2 className="font-display text-lg font-semibold text-ink">News sentiment</h2>
          <SentimentLabel label={data?.label} />
        </div>
        <button
          type="button"
          onClick={refresh}
          disabled={isFetching}
          className="text-xs text-accent hover:underline disabled:opacity-50"
        >
          {isFetching ? "Analysing headlines…" : "Refresh"}
        </button>
      </div>

      {error && !data && <p className="mt-3 text-sm text-slate-500">Sentiment unavailable right now.</p>}

      {data && (
        <>
          <div className="mt-4">
            <div className="relative h-2 rounded-full bg-gradient-to-r from-rose-300 via-slate-200 to-emerald-300">
              <div
                className="absolute -top-1 h-4 w-1.5 -translate-x-1/2 rounded-full bg-ink"
                style={{ left: `${pct}%` }}
                aria-label={`Sentiment ${s ?? "n/a"}`}
              />
            </div>
            <div className="mt-1 flex justify-between text-[10px] uppercase tracking-wider text-slate-400">
              <span>Negative</span>
              <span>Positive</span>
            </div>
          </div>

          <div className="mt-4 grid grid-cols-3 gap-4 text-sm">
            <Stat label="Score" value={s == null ? "—" : `${s >= 0 ? "+" : ""}${s.toFixed(2)}`} />
            <Stat label="Articles (30d)" value={`${data.count}`} sub={`+${data.positive} / −${data.negative} / ${data.neutral} neutral`} />
            <Stat
              label="7d trend"
              value={data.trend == null ? "—" : `${data.trend > 0 ? "▲" : data.trend < 0 ? "▼" : "•"} ${Math.abs(data.trend).toFixed(2)}`}
            />
          </div>

          {data.headlines.length > 0 && (
            <ul className="mt-5 divide-y divide-slate-100 border-t border-slate-100">
              {data.headlines.map((h) => (
                <li key={h.title} className="flex items-start gap-3 py-2.5 text-sm">
                  <span className={`w-12 shrink-0 text-right font-semibold tabular-nums ${scoreTone(h.score)}`}>
                    {h.score >= 0 ? "+" : ""}
                    {h.score.toFixed(2)}
                  </span>
                  <span className="min-w-0">
                    {h.link ? (
                      <a href={h.link} target="_blank" rel="noreferrer" className="text-slate-800 hover:text-accent hover:underline">
                        {h.title}
                      </a>
                    ) : (
                      <span className="text-slate-800">{h.title}</span>
                    )}
                    <span className="ml-2 text-xs text-slate-400">
                      {[h.source, fmtDate(h.published)].filter(Boolean).join(" · ")}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          )}
          <p className="mt-3 text-[11px] text-slate-400">
            FinBERT on Google News headlines, recency-weighted. Blended into the composite at a small weight and can move
            the rating by at most one notch.
          </p>
        </>
      )}
    </div>
  );
}

function Stat({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div>
      <p className="text-[10px] font-medium uppercase tracking-wider text-slate-500">{label}</p>
      <p className="mt-0.5 text-lg font-semibold text-ink">{value}</p>
      {sub && <p className="text-[11px] text-slate-500">{sub}</p>}
    </div>
  );
}
