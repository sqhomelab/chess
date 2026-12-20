-- Roles live outside schema.sql. Password is set out of band, never in git:
--   ALTER ROLE dash PASSWORD '...';   (value from /opt/stacks/chess-dashboard/.env)
DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'dash') THEN
    CREATE ROLE dash LOGIN;
  END IF;
END
$$;
