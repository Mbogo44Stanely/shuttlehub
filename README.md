# BADMINTON HUB
Central Region university badminton community platform.

## Phase 1 delivered
- Django project and virtual environment
- Email-based custom user model
- Role catalogue and scoped role assignments
- Hierarchical organisations
- Individual and institutional memberships
- Player-to-organisation affiliations
- Django admin and initial REST API
- Initial Central Region organisation and system roles

## Run
./scripts/create_superuser.sh
./scripts/run_backend.sh

Health: http://127.0.0.1:8000/api/health/
Admin: http://127.0.0.1:8000/admin/

SQLite is the default local database. Configure DATABASE_URL in .env for PostgreSQL.
Do not expose this starter API publicly before adding object-level permissions,
approval workflows, rate limiting, HTTPS and production security configuration.
# shuttlehub
