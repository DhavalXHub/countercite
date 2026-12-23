alter table chunks add column search tsvector
    generated always as (to_tsvector('english', section || ' ' || text)) stored;
create index chunks_search on chunks using gin (search);
