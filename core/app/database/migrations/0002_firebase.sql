-- L'identité vient maintenant de Firebase, vérifiée par la Gateway.
DROP TABLE IF EXISTS sessions;

ALTER TABLE users DROP COLUMN oidc_issuer;
ALTER TABLE users DROP COLUMN oidc_subject;
ALTER TABLE users ADD COLUMN firebase_uid text UNIQUE;
ALTER TABLE users ADD COLUMN email text;