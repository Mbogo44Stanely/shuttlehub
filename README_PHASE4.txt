BADMINTON HUB - PHASE 4 FOUNDATION PATCH

This patch adds the first campus-team competition foundation while preserving
the existing individual competition engine.

INSTALLATION
1. Back up the project and database first.
2. Copy the team_competitions directory into backend/team_competitions/.
3. In backend/config/settings.py add:
       "team_competitions",
   to INSTALLED_APPS.
4. In backend/config/urls.py add:
       path("api/v1/team-competitions/", include("team_competitions.urls")),
   and ensure include is already imported (it is in the supplied source).
5. From the project root run:
       cd backend
       ../.venv/bin/python manage.py check
       ../.venv/bin/python manage.py makemigrations team_competitions
       ../.venv/bin/python manage.py migrate
       ../.venv/bin/python manage.py check

API ROUTES
GET/POST /api/v1/team-competitions/competitions/<competition_id>/teams/
GET/POST /api/v1/team-competitions/teams/<team_uuid>/roster/
GET/POST /api/v1/team-competitions/competitions/<competition_id>/pools/
GET/POST /api/v1/team-competitions/pools/<pool_uuid>/teams/
GET/POST /api/v1/team-competitions/competitions/<competition_id>/ties/
GET/POST /api/v1/team-competitions/ties/<tie_uuid>/matches/
POST     /api/v1/team-competitions/tie-matches/<match_uuid>/result/

IMPORTANT LIMITATIONS OF THIS FIRST FOUNDATION PATCH
- It establishes the team, roster, pool, tie and tie-match data structures.
- It does not yet generate KUSF pool allocations or knockout progression.
- It does not yet implement live rally scoring or WebSockets.
- Team tie results are updated from completed individual tie matches.
- Campus team rankings and configurable points allocation come in a later stage.
- The doubles validation enforces active roster membership, two players per side,
  prohibits the two singles players pairing together, and requires a third
  distinct player if a singles player is reused in doubles.
- The existing individual competition draw algorithm and manager permissions
  require a separate, tested patch before production use.
