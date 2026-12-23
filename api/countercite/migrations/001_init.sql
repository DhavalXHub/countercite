create extension if not exists vector;

create table papers (
    id bigint generated always as identity primary key,
    arxiv_id text not null,
    version int not null,
    title text not null,
    authors text[] not null,
    abstract text not null,
    published date not null,
    content_hash text,
    status text not null check (status in ('ready', 'skipped')),
    skip_reason text,
    unique (arxiv_id, version)
);

create table chunks (
    id bigint generated always as identity primary key,
    paper_id bigint not null references papers (id) on delete cascade,
    ord int not null,
    section text not null,
    page_start int not null,
    page_end int not null,
    text text not null,
    content_hash text not null,
    embed_model text not null,
    embedding vector(384) not null,
    unique (paper_id, ord)
);

create index chunks_embedding on chunks using hnsw (embedding vector_cosine_ops);
