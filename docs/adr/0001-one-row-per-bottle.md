# One row per Bottle

Every physical Bottle is its own database row, linked to its Wine, with an optional location (a Hole in a Rack, or a Box) and its own Bottle size. The first draft instead stored only a Wine reference in each Rack Hole and a count in each Box, so the number of Bottles was derived from the layout. We chose explicit Bottles because Capture comes before the Rack editor (Bottles must exist before they have a place), Bottle size differs between Bottles of the same Wine, and Events ("drunk") need a specific Bottle to point at.

## Consequences

- The Bottle count of a Wine is a `COUNT` over its Bottles, never a stored number.
- A Box holds Bottles through their location, not through a count field.
