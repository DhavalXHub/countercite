-- A paper with no owner belongs to the shared library; otherwise only its owner sees it.
alter table papers add column owner_id text references "user" (id) on delete cascade;
alter table papers drop constraint papers_arxiv_id_version_key;
create unique index papers_version_owner on papers (arxiv_id, version, coalesce(owner_id, ''));
create index papers_owner on papers (owner_id);

create table usage (
    subject text not null,
    day date not null,
    count int not null default 0,
    primary key (subject, day)
);

create table cache (
    key text primary key,
    owner_id text references "user" (id) on delete cascade,
    value jsonb not null,
    created timestamptz not null default now()
);

create table chats (
    id bigint generated always as identity primary key,
    user_id text not null references "user" (id) on delete cascade,
    title text not null,
    messages jsonb not null,
    created timestamptz not null default now()
);
create index chats_user on chats (user_id, id desc);

create table examples (
    id bigint generated always as identity primary key,
    question text not null unique,
    payload jsonb not null
);

create table settings (key text primary key, value text not null);

create table audit_log (
    id bigint generated always as identity primary key,
    at timestamptz not null default now(),
    actor text not null,
    action text not null,
    detail text not null default ''
);
