# System Architecture - Phase 1
Modular monolith using Django, Django REST Framework and PostgreSQL-compatible data models.
SQLite is used by default for local development. Apps: accounts, organisations, memberships.
Future apps: competitions, rankings, messaging, wallets, finance, training, venues, equipment, sponsorships, notifications and analytics.
Production requires HTTPS, secure secrets, hardened permissions, rate limits, audit logs and deployment security review.
