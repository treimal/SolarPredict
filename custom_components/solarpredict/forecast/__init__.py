"""Pure-Python solar forecast engine.

No Home Assistant imports allowed in this package — it must stay
unit-testable in isolation (see /tests). HA wiring (coordinator, sensors,
config flow) lives one level up and calls into this package.
"""
