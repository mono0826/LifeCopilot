"""Neo4j node / relation type definitions."""

# ---- Node labels ----
N_USER = "User"
N_FACT = "Fact"
N_PREFERENCE = "Preference"
N_TAG = "Tag"
N_SOURCE = "Source"

# ---- Relation types ----
R_HAS_FACT = "HAS_FACT"
R_HAS_PREFERENCE = "HAS_PREFERENCE"
R_TAGGED = "TAGGED"
R_FROM_SOURCE = "FROM_SOURCE"
R_RELATED_TO = "RELATED_TO"

# ---- Property keys ----
P_ID = "id"
P_TEXT = "text"
P_CREATED_AT = "created_at"
P_SOURCE = "source"
