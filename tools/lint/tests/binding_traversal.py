"""Require observed passes for the pinned Engine's private traversal controls."""

import subprocess

from tools.lint.tests.binding_literals import ROOT

CONTROLS = (
    "shared_paths_and_cycles_charge_per_start_independent_of_site_order",
    "shortest_lexical_path_and_all_failed_edges_survive_cycles",
    "traversal_counts_visited_edges_before_cache_hits",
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
        if lines.count(f"test equipment::tests::{name} ... ok") != 1:
            raise ValueError(f"missing unique traversal pass: {name}")


if __name__ == "__main__":
    output = engine_tests(
        "equipment::", "--format", "pretty", "--color", "never"
    ).decode()
    print(output, end="")
    check_traversal(output)
