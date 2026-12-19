// SPDX-License-Identifier: AGPL-3.0-only
// One model-free Stract index per request. The parent creates and removes
// a fresh private working directory. No URLs are fetched by this process.
use anyhow::{ensure, Result};
use serde::Deserialize;
use std::{collections::HashSet, io::Read, sync::Arc};
use stract::{
    index::Index, inverted_index::ShardId, searcher::{LocalSearcher, SearchQuery},
    webpage::{Html, Webpage},
};
use tokio::sync::RwLock;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    terms: String,
    rows: Vec<Row>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Row {
    title: String,
    url: String,
    #[serde(default)]
    summary: String,
}

fn escape(s: &str) -> String {
    s.replace('&', "&amp;").replace('<', "&lt;").replace('>', "&gt;")
}

async fn run() -> Result<()> {
    let mut bytes = Vec::new();
    std::io::stdin().take(524289).read_to_end(&mut bytes)?;
    ensure!(bytes.len() <= 524288);
    let input: Input = serde_json::from_slice(&bytes)?;
    ensure!(!input.terms.trim().is_empty() && input.terms.chars().count() <= 200);
    ensure!(input.terms.chars().all(|c| c.is_alphanumeric() || c == ' '));
    ensure!(input.terms.split_whitespace().count() <= 16);
    ensure!((1..=50).contains(&input.rows.len()));
    let mut urls = HashSet::new();
    let mut index = Index::open("index")?;
    index.set_shard_id(ShardId::Backbone(0));
    index.inverted_index.prepare_writer()?;
    for row in &input.rows {
        let suffix = row.url.strip_prefix("https://doi.org/10.1371/journal.").unwrap_or("");
        ensure!((1..=80).contains(&suffix.len()));
        ensure!(suffix.bytes().all(|b| b.is_ascii_alphanumeric() || b == b'.'));
        ensure!(urls.insert(row.url.clone()));
        ensure!(!row.title.trim().is_empty() && row.title.chars().count() <= 1500);
        ensure!(row.summary.chars().count() <= 4000);
        let title = escape(&row.title);
        let summary = escape(&row.summary);
        let html = format!("<html><head><title>{title}</title></head><body><article><p>{title}. {summary}</p></article></body></html>");
        index.insert(&Webpage::from(Html::parse(&html, &row.url)?))?;
    }
    index.commit()?;
    let searcher = LocalSearcher::builder(Arc::new(RwLock::new(index))).build();
    ensure!(searcher.num_documents().await == urls.len() as u64);
    let result = searcher.search(&SearchQuery {
        query: input.terms, num_results: 10, safe_search: true, ..Default::default()
    }).await?;
    let mut hits = Vec::new();
    for row in result.webpages {
        ensure!(urls.remove(&row.url));
        hits.push(row.url);
    }
    ensure!(hits.len() <= 10);
    println!("{}", serde_json::to_string(&hits)?);
    Ok(())
}

#[tokio::main(flavor = "current_thread")]
async fn main() {
    std::panic::set_hook(Box::new(|_| {}));
    if run().await.is_err() {
        std::process::exit(1);
    }
}
