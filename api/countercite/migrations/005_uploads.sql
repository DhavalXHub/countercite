-- Uploaded files are deleted after a day; NULL means the paper does not expire.
alter table papers add column expires_at timestamptz;
create index papers_expires on papers (expires_at) where expires_at is not null;
