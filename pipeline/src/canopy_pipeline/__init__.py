"""Generative Canopy scenario pipeline.

A scenario (district, planting strategy, priority-place weights, canopy target) goes through
four steps, each a plug-in point:

    select   -> where the strategy would plant (canopy_pipeline.select)
    shade    -> hourly shade on sidewalks before/after (canopy_pipeline.shade)
    heat     -> felt heat on a 10 m grid, 1-6 p.m. (canopy_pipeline.heat)
    summarize-> totals and who would have to plant (canopy_pipeline.whoplants)

The same code runs locally (dev server, precompute CLI) and in AWS Lambda / Step Functions.
"""

__version__ = "0.1.0"
