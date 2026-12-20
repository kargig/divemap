# Type Consistency and Coercion in Backend Models & Schemas

## Overview & Context

This document outlines recurring type mismatches encountered between the database layer (MySQL / SQLAlchemy ORM), the API layer (FastAPI / Pydantic), and client payloads (JSON / JavaScript). It provides architectural context, explains why subtle bugs or false change diffs occur, and serves as a technical proposal for future consolidation.

---

## 1. Identified Type Inconsistencies

### A. `Decimal` vs. `Float` (SQLAlchemy vs. Pydantic / JSON)
* **The Root Cause:**
  * In MySQL, physical measurements and geographic coordinates are stored as fixed-point columns:
    * `latitude`: `DECIMAL(10, 8)`
    * `longitude`: `DECIMAL(11, 8)`
    * `max_depth`: `DECIMAL(6, 3)`
    * `shore_direction`: `DECIMAL(5, 2)`
    * `shore_direction_distance_m`: `DECIMAL(8, 2)`
  * By standard Python DBAPI (PEP 249) and SQLAlchemy defaults, `DECIMAL` columns instantiate Python **`decimal.Decimal`** objects upon retrieval.
  * In contrast, the JSON specification (RFC 8259) and JavaScript only support IEEE 754 floating-point numbers. Pydantic request and response schemas therefore type these fields as **`float | None`**.
* **The Impact:**
  * **Python Equality Fails:** In Python, comparing a `Decimal` to a `float` with identical numeric value evaluates to `False`:
    ```python
    from decimal import Decimal
    Decimal("37.59504999") == 37.59504999  # Returns False!
    ```
  * **False Audit Diffs:** When updating an entity with unchanged coordinates, standard equality checks (`before[k] != after[k]`) flag coordinates as modified.
  * **Repetitive Casts:** Over 55 places in `backend/app/` manually wrap coordinates in `float(site.latitude)` or execute custom epsilon comparisons (`abs(float(a) - float(b)) > 1e-7`) before passing them to spatial algorithms (Haversine, GeoJSON, OpenLayers, Open-Meteo).
  * **JSON Serializer Crashes:** `orjson.dumps()` raises `TypeError: Object of type Decimal is not JSON serializable` unless explicitly converted or custom-serialized.

### B. `Date` & `DateTime` vs. ISO Strings
* **The Root Cause:**
  * SQLAlchemy models yield `datetime.date` or `datetime.datetime` objects.
  * Payloads from HTTP clients, form submissions, or cached JSON representations arrive as strings (`"2026-10-24"` or `"2026-10-24T12:00:00Z"`).
* **The Impact:**
  * `date(2026, 10, 24) == "2026-10-24"` evaluates to `False`.
  * Comparing timezone-aware datetimes with naive datetimes raises:
    `TypeError: can't compare offset-naive and offset-aware datetimes`.

### C. `UUID` vs. String
* **The Root Cause:**
  * SQLAlchemy stores UUIDs as `CHAR(36)` or custom UUID types, yielding `uuid.UUID` objects in Python.
  * Clients and query parameters submit string UUIDs.
* **The Impact:**
  * `uuid.UUID("...") == "..."` evaluates to `False`.

### D. Enums vs. Plain Strings
* **The Root Cause:**
  * SQLAlchemy models frequently use Python enum classes (e.g. `OwnershipStatus.unclaimed`).
  * API endpoints accept strings (`"unclaimed"`), or Pydantic parses them into string representations.
* **The Impact:**
  * Direct dictionary or tuple comparisons fail unless `.value` is explicitly checked.

---

## 2. Defensive Mitigation in Audit & Forensics (`EntityAuditService`)

Because `EntityAuditService` is a cross-cutting subsystem that logs lifecycle events across dozens of models (Sites, Dives, Certifications, Centers, Routes, Settings, Tags), it cannot assume that all models have unified typing.

It employs a defensive helper:
```python
def _are_values_equal(val1: Any, val2: Any) -> bool:
    """Compare two values handling type coercion (Decimal vs float, Date vs str, etc.)."""
    if val1 is val2:
        return True
    if val1 is None or val2 is None:
        return val1 is val2

    # Numeric & Decimal coercion with epsilon tolerance
    if isinstance(val1, Decimal):
        val1 = float(val1)
    if isinstance(val2, Decimal):
        val2 = float(val2)

    if isinstance(val1, (int, float)) and isinstance(val2, (int, float)):
        if isinstance(val1, float) or isinstance(val2, float):
            return abs(float(val1) - float(val2)) < 1e-7
        return val1 == val2

    # Dates, datetimes, and UUIDs vs string representations
    if isinstance(val1, (datetime, date, time)):
        val1 = val1.isoformat()
    if isinstance(val2, (datetime, date, time)):
        val2 = val2.isoformat()

    if isinstance(val1, uuid.UUID):
        val1 = str(val1)
    if isinstance(val2, uuid.UUID):
        val2 = str(val2)

    return val1 == val2
```
This guarantees that false diffs are eliminated regardless of ORM column defaults.

---

## 3. Proposal for Future Consolidation

To remove redundant `float(...)` casts and harmonize typing across the backend, consider the following roadmap:

### Phase 1: SQLAlchemy `asdecimal=False`
Configure coordinate and depth columns on `DiveSite`, `DivingCenter`, and `Dive` models:
```python
# Before
latitude = Column(DECIMAL(10, 8))
longitude = Column(DECIMAL(11, 8))
max_depth = Column(DECIMAL(6, 3))

# Proposed
latitude = Column(DECIMAL(10, 8, asdecimal=False))
longitude = Column(DECIMAL(11, 8, asdecimal=False))
max_depth = Column(DECIMAL(6, 3, asdecimal=False))
```
* **Advantage:** Preserves exact MySQL column definitions (`DECIMAL(10, 8)`) while automatically instructing SQLAlchemy to materialize them as native Python `float` instances.
* **Result:** Eliminates the need for manual `float(site.latitude)` across 55+ router and service call sites.

### Phase 2: Audit & Clean Up Legacy `float(...)` Casts
Once `asdecimal=False` is active and verified by the test suite, clean up verbose casting in:
* `backend/app/routers/dive_sites.py`
* `backend/app/routers/dives/dives_crud.py`
* `backend/app/routers/diving_centers.py`
* `backend/app/services/chat/`
* `backend/app/services/briefing_service.py`

### Phase 3: Pydantic Validator Uniformity
Standardize common field validators in `backend/app/schemas/` to parse and strip incoming dates and strings consistently, ensuring round-trip idempotency between JSON input and ORM storage.
