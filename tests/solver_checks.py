import test_reproduction
import test_readiness
import test_occupancy
import test_uncertainty
import test_logic
import test_oracles
import test_uai_inventory
import test_uai
import test_bayes
import test_imports
import eval_structure
import eval_splits
import eval_catalog
import eval_changes
import eval_paths
import eval_ranking
import eval_budgets
import eval_conceptnet
import eval_ablation
import eval_stv
import eval_forecast
import eval_metrics
import eval_methods
import eval_cases
import eval_workloads
import scale_workers
import scale_stream
import scale_atomspace
import scale_residual
import scale_sparse
import scale_indexed
import scale_profiling
import test_policy
import test_proof_law
import test_learning
import test_schedule
import test_replay
import test_ledger
import test_deduction
import test_scenarios
import test_grounding
import test_proof
import test_sampling
import test_hybrid
import test_junction
import test_planning
import test_tree
import test_elimination
import test_stv


def run(execute):
    test_elimination.run(execute)
    test_tree.run(execute)
    test_planning.run(execute)
    test_junction.run(execute)
    test_hybrid.run(execute)
    test_sampling.run(execute)
    test_proof.run(execute)
    test_grounding.run(execute)
    test_scenarios.run(execute)
    test_deduction.run(execute)
    test_ledger.run(execute)
    test_replay.run(execute)
    test_schedule.run(execute)
    test_learning.run(execute)
    test_proof_law.run(execute)
    test_policy.run(execute)
    scale_profiling.run(execute)
    scale_indexed.run(execute)
    scale_sparse.run(execute)
    scale_residual.run(execute)
    scale_atomspace.run(execute)
    scale_stream.run(execute)
    scale_workers.run(execute)
    eval_workloads.run(execute)
    eval_cases.run(execute)
    eval_methods.run(execute)
    eval_metrics.run(execute)
    eval_forecast.run(execute)
    eval_ablation.run(execute)
    eval_conceptnet.run(execute)
    eval_budgets.run(execute)
    eval_ranking.run(execute)
    eval_paths.run(execute)
    eval_changes.run(execute)
    eval_catalog.run(execute)
    eval_splits.run(execute)
    eval_structure.run(execute)
    test_imports.run(execute)
    test_bayes.run()
    test_uai.run()
    test_oracles.run()
    test_logic.run(execute)
    test_uncertainty.run(execute)
    test_occupancy.run(execute)
    test_readiness.run()
    test_reproduction.run()
    test_uai_inventory.run()
    eval_stv.run(execute)
    test_stv.run(execute)
