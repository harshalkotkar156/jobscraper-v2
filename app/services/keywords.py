"""Keyword extraction from job descriptions.

Approach (no heavy NLP deps):
 1. Match against a curated list of common tech/role keywords (case-insensitive,
    word-boundary). This catches things like "Python", "Kubernetes", "React".
 2. Add top capitalised multi-word phrases from the description (e.g. "Machine Learning").
 3. Add words from the job title (minus stopwords).
The result is a deduped, lowercased list of up to ~30 keywords per job.
"""
from __future__ import annotations

import re
from collections import Counter

# Curated dictionary — extend freely.
KEYWORD_DICT = {
    # Languages
    "python", "java", "javascript", "typescript", "go", "golang", "rust", "c++", "c#",
    "ruby", "php", "scala", "kotlin", "swift", "objective-c", "r", "matlab", "dart",
    "elixir", "erlang", "haskell", "perl", "bash", "shell", "sql", "nosql",
    # Frontend
    "react", "vue", "angular", "svelte", "next.js", "nuxt", "redux", "tailwind",
    "html", "css", "sass", "webpack", "vite",
    # Backend / frameworks
    "node.js", "nodejs", "express", "django", "flask", "fastapi", "spring", "spring boot",
    "rails", "laravel", ".net", "asp.net", "graphql", "rest", "grpc", "microservices",
    # Data / ML
    "machine learning", "deep learning", "nlp", "computer vision", "tensorflow", "pytorch",
    "scikit-learn", "pandas", "numpy", "spark", "hadoop", "kafka", "airflow", "dbt",
    "snowflake", "bigquery", "redshift", "databricks", "tableau", "looker", "powerbi",
    "etl", "data engineering", "data science", "data analyst", "llm", "genai",
    # Databases
    "postgres", "postgresql", "mysql", "mariadb", "mongodb", "redis", "elasticsearch",
    "cassandra", "dynamodb", "neo4j", "clickhouse",
    # Cloud / DevOps
    "aws", "gcp", "azure", "kubernetes", "k8s", "docker", "terraform", "ansible",
    "jenkins", "gitlab", "github actions", "ci/cd", "linux", "nginx", "rabbitmq",
    "prometheus", "grafana", "datadog", "splunk",
    # Roles / titles
    "frontend", "backend", "fullstack", "full-stack", "devops", "sre", "qa", "qa engineer",
    "manager", "lead", "senior", "junior", "principal", "staff", "intern",
    "product manager", "designer", "ux", "ui", "scrum", "agile",
    # Misc
    "remote", "hybrid", "on-site", "onsite", "contract", "permanent",
    "security", "blockchain", "web3", "solidity", "ethereum",
    "ios", "android", "mobile", "flutter", "react native",
}

STOPWORDS = {
    "the", "and", "for", "with", "you", "are", "our", "your", "will", "this", "that",
    "from", "have", "has", "all", "any", "can", "not", "but", "out", "who", "what",
    "their", "them", "they", "team", "work", "role", "job", "position", "company",
    "we", "us", "is", "to", "of", "in", "on", "as", "an", "be", "by", "at", "or",
    "a", "i", "it", "if", "do", "so", "no", "up", "off", "new",
}

WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9\+\#\.\-]{1,}")
PHRASE_RE = re.compile(r"\b([A-Z][a-zA-Z0-9]+(?:\s+[A-Z][a-zA-Z0-9]+){0,2})\b")


def _normalise(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower().strip())


def extract_keywords(title: str | None, description: str | None, *, max_keywords: int = 30) -> list[str]:
    text = " ".join(filter(None, [title or "", description or ""]))
    if not text.strip():
        return []
    low = text.lower()
    found: set[str] = set()

    # 1. Dictionary match (word boundary, case insensitive)
    for kw in KEYWORD_DICT:
        if " " in kw or any(c in kw for c in "+#./-"):
            if kw in low:
                found.add(kw)
        else:
            if re.search(rf"\b{re.escape(kw)}\b", low):
                found.add(kw)

    # 2. Title words (often the most signal)
    if title:
        for w in WORD_RE.findall(title):
            wl = w.lower()
            if len(wl) >= 3 and wl not in STOPWORDS:
                found.add(wl)

    # 3. Top capitalised phrases from description
    phrases = PHRASE_RE.findall(description or "")
    counts = Counter(_normalise(p) for p in phrases if len(p) > 3)
    for phrase, _n in counts.most_common(10):
        if phrase and phrase not in STOPWORDS:
            found.add(phrase)

    cleaned = sorted({k.strip() for k in found if k.strip() and len(k) <= 40})
    return cleaned[:max_keywords]
