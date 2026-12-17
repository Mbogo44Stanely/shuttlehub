# Database Design - Phase 1
accounts: User (UUID/email identity), Role, UserRole (global or organisation-scoped).
organisations: Organisation (hierarchy: region/university/club/team), OrganisationProfile.
memberships: Membership (individual or institutional), Affiliation (relationship with organisation).
Membership and affiliation are separate. Historical affiliations should be retained.
