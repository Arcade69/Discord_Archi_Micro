ALTER TABLE idempotency_keys ADD COLUMN response_json jsonb;

UPDATE idempotency_keys k
SET response_json = jsonb_build_object(
    'id', m.id,
    'channel_id', m.channel_id,
    'author_id', m.author_id,
    'author_name', u.username,
    'content', m.content,
    'created_at', m.created_at,
    'edited_at', m.edited_at
)
FROM messages m
JOIN users u ON u.id = m.author_id
WHERE m.id = k.message_id;

ALTER TABLE idempotency_keys ALTER COLUMN response_json SET NOT NULL;
