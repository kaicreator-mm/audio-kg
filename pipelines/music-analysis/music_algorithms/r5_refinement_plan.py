"""Offline B01/B02 descriptor-to-recipe planning; never invokes DSP."""
from .r5_recipe_proposal import propose, seal
from .r5_route_manifest import build_manifest
from .r5_recipe_join import join_draft


def plan_refinement(acoustic, vocal=None, *, ceiling_db=-1.0):
    """Return one sealed, non-executable C01/C02/join bundle.

    The planner and adapter agree on the inherited scalar meter margin.
    A proposed node remains HOLD until source-specific qualification; a
    symbolic NO_CHANGE is not proof of human-level audio quality.
    """
    proposal = propose(acoustic, vocal, ceiling_db=ceiling_db)
    manifest = build_manifest(proposal, acoustic)
    joined = join_draft(proposal, manifest)
    bundle = dict(schema='r5-refinement-plan-draft-v1', proposal=proposal,
                  manifest=manifest, joined=joined, state=joined['state'],
                  execution_authority=False, edit_eligible=False)
    bundle['bundle_id'] = seal(bundle)
    return bundle
