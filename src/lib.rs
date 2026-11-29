//! The Open Control Library's fault bundles, as data.
//!
//! This crate hands out the files of each fault bundle exactly as the repository tracks
//! them: the rule's CXF graph, its vector file and its card. It parses none of them, depends
//! on nothing, and loads, replays, compiles and compares no graph. A host loads the graph
//! into the Open Control Engine itself, at the engine commit [`ENGINE_PIN`] names.
//!
//! ```
//! let bundle = open_control_library::bundle("AHU-0001").expect("the library has AHU-0001");
//! assert_eq!(bundle.family(), "ahu");
//! assert!(bundle.graph().starts_with(b"{"));
//! assert!(bundle.card().starts_with("---\n"));
//! assert_eq!(open_control_library::ENGINE_PIN.len(), 40);
//! ```
//!
//! # What a commit of this crate carries
//!
//! Take the crate as a git dependency by `rev`. The bundles, their content ids and
//! [`ENGINE_PIN`] are those of that one commit, and nothing in them is stable across commits:
//! the library is converting its corpus once to the bundle contract in `SCHEMA.md` (the
//! graph regenerated from a text form, the vector format replaced, every content id
//! recomputed, the engine pin advanced). The functions here name roles (graph, vectors,
//! card), not files, so they keep their meaning through that conversion while the bytes they
//! return change. A result obtained at one commit is a result about that commit.
//!
//! Only bundles of kind `fault` are carried. The routine bundles are reference parts of a
//! sequence and are not in this crate.

#![no_std]
#![forbid(unsafe_code)]
#![deny(missing_docs)]

mod bundles;

/// The engine commit the bundles of this crate are verified against: the 40-hex content of
/// the repository's `ENGINE_PIN` file at the commit this crate was built from.
pub const ENGINE_PIN: &str = bundles::ENGINE_PIN;

/// The library commit this crate was built from, as 40 lower-case hex digits.
///
/// A commit cannot hold its own hash, so this is found at build time: from the checkout's
/// `.git` (a Cargo git dependency or a clone) or from the record `cargo package` writes.
/// It is `None` when the sources came with neither, and it does not say whether the
/// working tree was modified. A host that pins this crate by `rev` can require the two to
/// be equal.
pub const LIBRARY_COMMIT: Option<&str> = option_env!("OCL_LIBRARY_COMMIT");

/// The fault registry, `faults/registry.json`, as tracked: one row per bundle with its id,
/// family, name, method and status.
pub const FAULT_REGISTRY: &[u8] = bundles::FAULT_REGISTRY;

/// The kind of a bundle, as `SCHEMA.md` defines kinds.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum Kind {
    /// A fault detection rule: canonical points in, Boolean fault outputs out.
    Fault,
}

/// One bundle of the library: its id and the files a host needs to run and check it.
///
/// Every accessor returns the tracked file byte for byte. Nothing is normalised.
#[derive(Clone, Copy, Debug)]
pub struct Bundle {
    id: &'static str,
    family: &'static str,
    graph: &'static [u8],
    vectors: &'static [u8],
    card: &'static str,
}

impl Bundle {
    /// The bundle id, for example `AHU-0001`. It is unique in the library.
    #[must_use]
    pub const fn id(&self) -> &'static str {
        self.id
    }

    /// The kind of the bundle.
    #[must_use]
    pub const fn kind(&self) -> Kind {
        Kind::Fault
    }

    /// The equipment family key the bundle lives under, in lower case, for example `ahu`.
    #[must_use]
    pub const fn family(&self) -> &'static str {
        self.family
    }

    /// The rule's logic as a CXF JSON-LD document: the document a host loads into the engine.
    #[must_use]
    pub const fn graph(&self) -> &'static [u8] {
        self.graph
    }

    /// The bundle's vector file: its scenarios and the outputs the logic must produce.
    #[must_use]
    pub const fn vectors(&self) -> &'static [u8] {
        self.vectors
    }

    /// The bundle's card: Markdown with YAML front matter, which holds the points the rule
    /// needs, its parameters, its status and the verified stamp.
    #[must_use]
    pub const fn card(&self) -> &'static str {
        self.card
    }
}

/// Every bundle in the library, in ascending byte order of id.
#[must_use]
pub fn bundles() -> &'static [Bundle] {
    &bundles::BUNDLES
}

/// The bundle with exactly this id, or `None`. The comparison is byte for byte: `ahu-0001`
/// does not find `AHU-0001`.
#[must_use]
pub fn bundle(id: &str) -> Option<&'static Bundle> {
    let all = bundles();
    all.binary_search_by(|candidate| candidate.id.as_bytes().cmp(id.as_bytes()))
        .ok()
        .map(|index| &all[index])
}

#[cfg(test)]
mod tests {
    extern crate std;

    use super::{ENGINE_PIN, FAULT_REGISTRY, Kind, LIBRARY_COMMIT, bundle, bundles};
    use std::string::String;
    use std::vec::Vec;

    fn is_commit(text: &str) -> bool {
        text.len() == 40 && text.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
    }

    /// The ids the registry lists, read without a JSON parser: the value of every `"id"` key.
    fn registry_ids() -> Vec<String> {
        let text = core::str::from_utf8(FAULT_REGISTRY).expect("the registry is UTF-8");
        let mut ids: Vec<String> = text
            .split("\"id\"")
            .skip(1)
            .map(|rest| {
                let value = rest
                    .split('"')
                    .nth(1)
                    .expect("an id key has a string value");
                String::from(value)
            })
            .collect();
        ids.sort_by(|a, b| a.as_bytes().cmp(b.as_bytes()));
        ids
    }

    #[test]
    fn engine_pin_is_the_tracked_file() {
        assert!(is_commit(ENGINE_PIN));
        assert_eq!(include_str!("../ENGINE_PIN").trim(), ENGINE_PIN);
    }

    #[test]
    fn library_commit_is_a_full_commit_when_known() {
        if let Some(commit) = LIBRARY_COMMIT {
            assert!(is_commit(commit), "not a commit: {commit}");
        }
    }

    #[test]
    fn bundles_are_exactly_the_registry_rows_in_id_order() {
        let ids: Vec<&str> = bundles().iter().map(|b| b.id()).collect();
        assert!(!ids.is_empty());
        assert!(
            ids.windows(2)
                .all(|pair| pair[0].as_bytes() < pair[1].as_bytes())
        );
        assert_eq!(ids, registry_ids());
    }

    #[test]
    fn every_bundle_is_found_by_its_id_and_holds_its_own_files() {
        for expected in bundles() {
            let found = bundle(expected.id()).expect("a listed bundle is found");
            assert_eq!(found.id(), expected.id());
            assert_eq!(found.kind(), Kind::Fault);
            let prefix = expected
                .id()
                .split('-')
                .next()
                .expect("an id has a family prefix");
            assert_eq!(prefix.to_ascii_lowercase(), expected.family());
            assert!(found.graph().starts_with(b"{"), "{}: graph", expected.id());
            assert!(
                found.vectors().starts_with(b"{"),
                "{}: vectors",
                expected.id()
            );
            let id_line = std::format!("\nid: {}\n", expected.id());
            assert!(found.card().starts_with("---\n"), "{}: card", expected.id());
            assert!(
                found.card().contains(&id_line),
                "{}: card id",
                expected.id()
            );
        }
    }

    #[test]
    fn an_unknown_or_differently_spelled_id_is_not_found() {
        assert!(bundle("").is_none());
        assert!(bundle("AHU-0000").is_none());
        assert!(bundle("ahu-0001").is_none());
        assert!(bundle("AHU-0001 ").is_none());
        assert!(bundle("ZZZ-9999").is_none());
    }
}
