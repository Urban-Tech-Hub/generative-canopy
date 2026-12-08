"""Generative Canopy pipeline.

A setting (district; canopy strategy streets, public or goal; for goal, three priority sliders with
three positions each: 29 settings per district) goes through four steps, each with a replaceable engine:

    select   -> where the strategy would plant (canopy_pipeline.select)
    shade    -> hourly shade on sidewalks before/after, 8 AM to 5 PM (canopy_pipeline.shade)
    heat     -> felt heat on a 10 m grid over the afternoon (canopy_pipeline.heat)
    summarize-> totals and who would plant (canopy_pipeline.whoplants)

Every setting is built ahead by an operator and stored; the public tool only displays stored
results. The steps run locally (precompute and prebuild CLI, dev server); the deployed stack only serves
the stored files.
"""

__version__ = "0.3.0"
