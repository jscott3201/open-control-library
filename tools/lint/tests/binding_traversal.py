"""Require observed passes for the pinned Engine's private traversal controls.

The CLI accepts the reviewed index only. So the controls that need another one, such as an index
in which one chain leads around `oco:DerivedSignal`, run inside the Engine.
"""

import subprocess

from tools.lint.tests.binding_literals import ROOT

CONTROLS = (
    "equipment::tests::shared_paths_and_cycles_charge_per_start_independent_of_site_order",
    "equipment::tests::shortest_lexical_path_and_all_failed_edges_survive_cycles",
    "equipment::tests::traversal_counts_visited_edges_before_cache_hits",
    "assignment::controls::host_provided::a_class_passes_by_a_chain_and_cites_the_shortest_one",
    "assignment::controls::host_provided::a_chain_is_stopped_at_the_derived_signal",
)


def engine_tests(selector, *options):
    """Run one private test group after the gate's standalone build steps."""
    return subprocess.check_output(
        [
            "cargo",
            "test",
            "--locked",
            "--manifest-path",
            "../open-control/Cargo.toml",
            "--target-dir",
            "target/oce-build",
            "-p",
            "oce-bind",
            "--lib",
            selector,
            "--",
            *options,
        ],
        cwd=ROOT,
    )


def check_traversal(output):
    # A successful filtered harness exit alone includes zero tests and ignored tests.
    lines = output.splitlines()
    for name in CONTROLS:
        if lines.count(f"test {name} ... ok") != 1:
            raise ValueError(f"missing unique traversal pass: {name}")


if __name__ == "__main__":
    output = engine_tests(
        "equipment::", "host_provided::", "--format", "pretty", "--color", "never"
    ).decode()
    print(output, end="")
    check_traversal(output)
