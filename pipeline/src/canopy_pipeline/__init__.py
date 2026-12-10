"""Generative Canopy pipeline.

A setting is a district and four switches, one per kind of land (street trees, public land,
backyards and businesses, paved ground): 16 settings per district. Each goes through four
steps, each with a replaceable engine (config engines):

    select   -> where trees would stand: a placement engine lays out every site once per
                district (canopy_pipeline.placement), and a switch takes its land tier's trees
                (canopy_pipeline.select)
    shade    -> hourly shade on sidewalks before/after, 8 AM to 5 PM (canopy_pipeline.shade)
    heat     -> felt heat on a 10 m grid over the afternoon (canopy_pipeline.heat)
    summarize-> totals and who would plant (canopy_pipeline.whoplants)

Every setting is built ahead by an operator and stored; the public tool only displays stored
results. The steps run locally (precompute and prebuild CLI, dev server); the deployed stack only serves
the stored files.

Where the pipeline meets other work is listed in docs/app/integration.md.
"""

__version__ = "0.4.0"
