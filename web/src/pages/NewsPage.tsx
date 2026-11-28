import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { fetchNews, fetchNewsRegions } from "../api/client";
import { NewsGlobe } from "../components/NewsGlobe";
import type { NewsCompany } from "./newsCompanies";
import "./news.css";

const dateFormat = new Intl.DateTimeFormat(undefined, {
  month: "short",
  day: "numeric",
  hour: "numeric",
  minute: "2-digit",
});

export default function NewsPage() {
  const [region, setRegion] = useState("south-asia");
  const [input, setInput] = useState("");
  const [stock, setStock] = useState("");
  const [company, setCompany] = useState<NewsCompany>();
  const regions = useQuery({
    queryKey: ["news-regions"],
    queryFn: ({ signal }) => fetchNewsRegions(signal),
    staleTime: Infinity,
  });
  const feed = useQuery({
    queryKey: ["news-feed", stock || region, Boolean(stock)],
    queryFn: ({ signal }) => fetchNews(region, stock, signal),
    staleTime: 5 * 60_000,
    refetchInterval: 5 * 60_000,
  });
  const selected = regions.data?.find((item) => item.id === region);
  const title = company?.name ?? feed.data?.title ?? (stock || selected?.name || "South Asia");

  function selectRegion(id: string) {
    setRegion(id);
    setStock("");
    setCompany(undefined);
    setInput("");
  }

  function selectCompany(pin: NewsCompany) {
    setCompany(pin);
    setStock(pin.query);
    setInput(pin.ticker);
  }

  return (
    <div className="news-page">
      <header className="news-masthead">
        <div>
          <h1>Market news</h1>
          <p>Explore live headlines by company or region, or search for a stock.</p>
        </div>
        <form
          className="news-search"
          role="search"
          onSubmit={(event) => {
            event.preventDefault();
            const query = input.trim();
            if (query) {
              setCompany(undefined);
              setStock(query);
            }
          }}
        >
          <label className="sr-only" htmlFor="news-stock">Stock ticker or company name</label>
          <input id="news-stock" type="search" maxLength={100} placeholder="Search TCS, Infosys…" value={input}
            onChange={(event) => setInput(event.target.value)} />
          <button type="submit" disabled={!input.trim()}>Search</button>
        </form>
      </header>
      <div className="news-grid">
        <div>
          <NewsGlobe
            regions={regions.data ?? []}
            selected={stock ? "" : region}
            selectedCompany={company?.ticker}
            onSelect={selectRegion}
            onSelectCompany={selectCompany}
          />
          {regions.isError && <button className="news-retry" onClick={() => void regions.refetch()}>Retry loading regions</button>}
        </div>
        <section className="news-feed" aria-labelledby="news-feed-title" aria-busy={feed.isPending}>
          <header className="news-feed-header">
            <div>
              <p>{stock ? "Stock news" : "Top headlines"}</p>
              <h2 id="news-feed-title">{title}</h2>
              {company && <span>{company.ticker} · {company.location}</span>}
              {!stock && (feed.data?.market || selected?.market) &&
                <span>{feed.data?.market ?? selected?.market} edition</span>}
            </div>
            {stock
              ? <button type="button" className="news-retry" onClick={() => selectRegion(region)}>{company ? "Back to regional news" : "Clear search"}</button>
              : <button type="button" className="news-retry" onClick={() => void feed.refetch()}>Refresh</button>}
          </header>
          {feed.data?.ticker && (
            <Link className="news-stock-link" to={`/stock/${encodeURIComponent(feed.data.ticker)}`}>
              View {feed.data.ticker} analysis and sentiment
            </Link>
          )}
          {feed.isPending && <p role="status" className="news-feed-status">Loading headlines…</p>}
          {feed.isError && (
            <p role="status" className="news-feed-status">
              Headlines are temporarily unavailable.{" "}
              <button type="button" className="news-retry" onClick={() => void feed.refetch()}>Try again</button>
            </p>
          )}
          {feed.data?.articles.length === 0 && (
            <p role="status" className="news-feed-status">
              {stock ? "No recent headlines found. Try the company’s full name or ticker." : "No recent headlines found for this region."}
            </p>
          )}
          <ul className="news-headlines">
            {feed.data?.articles.map((article) => (
              <li key={article.title}>
                <div className="news-article-meta">
                  <span>{article.source ?? "Google News"}</span>
                  {article.published && <time dateTime={article.published}>{dateFormat.format(new Date(article.published))}</time>}
                </div>
                <a href={article.link} target="_blank" rel="noreferrer">{article.title}</a>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </div>
  );
}
