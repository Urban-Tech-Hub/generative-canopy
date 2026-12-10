"""Land class of a tax lot: who controls it, read from MapPLUTO.

This is the owner split of the planting land layer, and the one place it is written down.
scripts/planting_land.py (the layer) and scripts/build_app_data.py (the tool's district files)
both call lot_classes, so the land analysis, the map's lots and the who-would-plant figures
cannot drift apart. Change a rule here, add a row to pipeline/tests/test_sites.py, then rebuild
both (docs/app/planting-sites-contract.md, "Changing the owner split").

The classes are the ids of config landClasses, less "street": a tax lot is never street. Each
class belongs to one land tier (config landTiers) and one who-would-plant row (config
whoPlants).

Build-time only: it needs pandas, which the pipeline's runtime does not, so pandas is imported
when the function is called.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pandas as pd

# The MapPLUTO columns the rules read.
COLUMNS = ("OwnerName", "OwnerType", "LandUse", "BldgClass")

LOT_CLASSES = (
    "park", "public_housing", "public_school", "other_public", "state_federal",
    "home", "apartment", "institution", "commercial", "industrial_other",
)

# Owner names that mark a private firm, whatever else the name contains.
FIRM = r"LLC|L\.L\.C|\bINC\b|CORP|FUND|PARTNERSHIP|REALTY|\bL\.?P\b"
CITY = r"^NYC |^NEW YORK CITY |CITY OF NEW YORK"
STATE_FEDERAL = (
    r"\bMTA\b|TRANSIT AUTHORITY|LONG ISLAND RAIL|\bLIRR\b|METROPOLITAN TRANSPORTATION|PORT AUTHORITY"
    r"|DORMITORY AUTHORITY|^NYS |^N Y S |STATE OF NEW YORK|NEW YORK STATE|UNITED STATES|POSTAL SERVICE"
    r"|CITY UNIVERSITY"
)


def lot_classes(lots: pd.DataFrame) -> pd.Series:
    """The land class of each lot, as a Series of class ids on the frame's index.

    Rules are applied in order and a later rule overrides an earlier one:

    1. By land use (LandUse): 01 one and two family -> home; 02, 03 multifamily -> apartment;
       04, 05, 10 mixed, commercial, parking -> commercial; 08, 09 institutions, open space ->
       institution; everything else -> industrial_other.
    2. By owner type (OwnerType), where the lot is not residential: C (City) -> other_public;
       O (other public authority, State or federal) -> state_federal.
    3. By owner name, where the lot is not residential and the name is not a firm's: City
       names -> other_public; State, federal, MTA and public-authority names -> state_federal.
       This catches public owners MapPLUTO marks only as tax-exempt (OwnerType X).
    4. Residential lots a public authority owns (OwnerType O) -> public_housing. NYCHA campuses
       converted under PACT/RAD keep OwnerType O under a new owner name.
    5. City-owned open space (LandUse 09, OwnerType C) or a Parks owner name -> park.
    6. School buildings (BldgClass W...) owned by the City or tax-exempt, or an education
       owner name -> public_school.
    7. A Housing Authority owner name -> public_housing.
    """
    import pandas as pd

    owner = lots["OwnerName"].fillna("").str.upper()
    otype = lots["OwnerType"].fillna("")
    lu = lots["LandUse"].fillna("")
    bc = lots["BldgClass"].fillna("")
    res = lu.isin(["01", "02", "03"])
    cls = pd.Series("industrial_other", index=lots.index)
    cls[lu == "01"] = "home"
    cls[lu.isin(["02", "03"])] = "apartment"
    cls[lu.isin(["04", "05", "10"])] = "commercial"
    cls[lu.isin(["08", "09"])] = "institution"
    cls[(otype == "C") & ~res] = "other_public"
    cls[(otype == "O") & ~res] = "state_federal"
    firm = owner.str.contains(FIRM)
    cls[owner.str.contains(CITY) & ~firm & ~res] = "other_public"
    cls[owner.str.contains(STATE_FEDERAL) & ~firm & ~res] = "state_federal"
    cls[(otype == "O") & res] = "public_housing"
    cls[(lu == "09") & (otype == "C") | owner.str.contains("PARKS AND RECREATION")] = "park"
    cls[(bc.str.startswith("W") & otype.isin(["C", "X"])) | owner.str.contains("EDUCATION|SCHOOL CONSTRUCTION")] = "public_school"
    cls[owner.str.contains("HOUSING AUTHORITY")] = "public_housing"
    return cls
