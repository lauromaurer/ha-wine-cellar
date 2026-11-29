# Locations are Rack + Row, not Holes

A Bottle's location is a Row of a Rack ("Regal A, Reihe 5"), a Box, or none (not placed). The first concept addressed single Holes by row and column. We dropped the column because a Row holds only about eight Bottles, so the Row is enough to find a Bottle by eye, and keeping each Bottle's exact Hole up to date after every opening and putting back is work nobody would do at the rack. Racks are uniform (`rows × bottles per row`, standard 0.75 l bottles only), so a Row's capacity is simply the Rack's bottles per row.

## Consequences

- The cellar view fills the first N circles of a Row with the types of its N Bottles; order within a Row means nothing.
- Capacity (per Row and per Box) and "a Box holds only its own Wine" are checked in the backend, inside the same transaction as the move.
- Opening a Bottle frees its place but remembers it; Put back returns it there if there is still room, otherwise the Bottle is not placed. Finishing forgets the place.
- Counts stay `COUNT`s over Bottles (ADR 0001); a Row or Box stores no count.
