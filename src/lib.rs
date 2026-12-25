//! The Open Control Library's fault bundles, point dictionaries and ontologies, as data.
//!
//! This crate hands out the files of each fault bundle exactly as the repository tracks
//! them: the rule's CXF graph, its vector file and its card. It parses none of them, depends
//! on nothing, and loads, replays, compiles and compares no graph. A host loads the graph
//! into the Open Control Engine itself, at the engine commit [`ENGINE_PIN`] names.
//!
//! ```
//! let bundle = open_control_library::bundle("AHU-0001").expect("the library has AHU-0001");
//! assert_eq!(bundle.family(), "ahu");
//! assert!(open_control_library::dictionary(bundle.family()).is_some());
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

// The tests use the standard library, and compile the build script's commit search, which
// needs it, again here so that its cases are tested.
#![cfg_attr(not(test), no_std)]
#![forbid(unsafe_code)]
#![deny(missing_docs)]

mod bundles;

#[cfg(test)]
#[path = "../build.rs"]
mod build_script;

/// The engine commit the bundles of this crate are verified against: the 40-hex content of
/// the repository's `ENGINE_PIN` file at the commit this crate was built from.
pub const ENGINE_PIN: &str = bundles::ENGINE_PIN;

/// The library commit this crate was built from, as 40 lower-case hex digits.
///
/// A commit cannot hold its own hash, so this is found at build time: from the record
/// `cargo package` writes, or else from the checkout's `.git` (a Cargo git dependency or a
/// clone). It is `None` when the sources came with neither, which is the case for a vendored
/// copy (`cargo vendor` keeps no `.git` and no packaging record), and when the packaging
/// record says the sources were modified. Read from a `.git`, it does not say whether the
/// working tree was modified. A host that pins this crate by `rev` can require the two to be
/// equal when this is `Some`, and must not require `Some`.
pub const LIBRARY_COMMIT: Option<&str> = option_env!("OCL_LIBRARY_COMMIT");

/// The bundle index, `registry.json`, as tracked. Only rows of kind `fault`
/// have embedded bundle data.
pub const REGISTRY: &[u8] = bundles::REGISTRY;

/// The list of retired ids, `retired-ids.json` (`ocl/retired-ids/v1`), as tracked. Each entry
/// names a retired id, the release that retired it and the live rules that replace it.
/// [`bundle`] does not find a retired id.
pub const RETIRED_IDS: &[u8] = bundles::RETIRED_IDS;

/// The ontology pin record as tracked, including namespaces and vocabulary digests.
pub const ONTOLOGY_PINS: &[u8] = bundles::ONTOLOGY_PINS;

/// The library's own Turtle vocabulary, pinned by `local` in [`ONTOLOGY_PINS`].
pub const LIBRARY_VOCABULARY: &[u8] = bundles::LIBRARY_VOCABULARY;

/// The N-Triples extension to Brick, pinned by `oco` in [`ONTOLOGY_PINS`].
pub const ONTOLOGY_EXTENSION: &[u8] = bundles::ONTOLOGY_EXTENSION;

/// Every (family, tracked point dictionary bytes) pair, in ascending byte order of family.
#[must_use]
pub fn dictionaries() -> &'static [(&'static str, &'static [u8])] {
    &bundles::DICTIONARIES
}

/// The point dictionary for an exact [`Bundle::family`] key, or `None`.
/// The host follows the dictionary's own `imports`.
#[must_use]
pub fn dictionary(family: &str) -> Option<&'static [u8]> {
    let all = dictionaries();
    all.binary_search_by_key(&family, |&(key, _)| key)
        .ok()
        .map(|index| all[index].1)
}

/// The kind of a bundle, as `SCHEMA.md` defines kinds.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum Kind {
    /// A fault detection rule: canonical points in, Boolean fault outputs out.
    Fault,
}

/// One bundle of the library: its id and the files a host needs to run and check it.
///
/// Every accessor returns the tracked file byte for byte. Nothing is normalised. Its `Debug`
/// form shows the id, the family and the length of each file, not the files.
#[derive(Clone, Copy)]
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
    /// needs, its parameters, its status and the verified stamp. A parameter can state the
    /// smallest and the largest value a host may set (`min`, `max`). The engine does not read
    /// the card, so a host checks its site values against these limits itself.
    #[must_use]
    pub const fn card(&self) -> &'static str {
        self.card
    }
}

impl core::fmt::Debug for Bundle {
    fn fmt(&self, f: &mut core::fmt::Formatter<'_>) -> core::fmt::Result {
        f.debug_struct("Bundle")
            .field("id", &self.id)
            .field("family", &self.family)
            .field("graph_len", &self.graph.len())
            .field("vectors_len", &self.vectors.len())
            .field("card_len", &self.card.len())
            .finish()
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
    use super::{ENGINE_PIN, Kind, LIBRARY_COMMIT, REGISTRY, RETIRED_IDS, bundle, bundles};
    use super::{LIBRARY_VOCABULARY, ONTOLOGY_EXTENSION, ONTOLOGY_PINS, dictionaries, dictionary};
    use std::vec::Vec;

    #[test]
    fn dictionaries_resolve_by_exact_family_and_match_the_tree() {
        let mut families: Vec<_> = std::fs::read_dir("points")
            .unwrap()
            .map(|entry| entry.unwrap().file_name().into_string().unwrap())
            .filter_map(|name| name.strip_suffix(".points.json").map(str::to_owned))
            .collect();
        families.sort();
        assert_eq!(families.len(), dictionaries().len());
        for (expected, &(family, bytes)) in families.iter().zip(dictionaries()) {
            assert_eq!(family, expected);
            assert_eq!(dictionary(family), Some(bytes));
            assert_eq!(
                bytes,
                std::fs::read(format!("points/{family}.points.json")).unwrap()
            );
        }
        for item in bundles() {
            assert!(dictionary(item.family()).is_some());
        }
        assert_eq!(dictionary("AHU"), None);
        assert_eq!(dictionary(""), None);
    }

    #[test]
    fn ontology_roles_match_their_tracked_bytes() {
        for (name, bytes) in [
            ("ontology-pins.json", ONTOLOGY_PINS),
            ("ocl-vocabulary.ttl", LIBRARY_VOCABULARY),
            ("brick-extension.nt", ONTOLOGY_EXTENSION),
        ] {
            assert_eq!(
                bytes,
                std::fs::read(format!("routines/ontology/{name}")).unwrap()
            );
        }
    }

    fn is_commit(text: &str) -> bool {
        text.len() == 40 && text.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
    }

    /// Canonical rows have adjacent id and kind lines at exactly six spaces.
    fn registry_ids() -> Vec<&'static str> {
        let text = core::str::from_utf8(REGISTRY).expect("the registry is UTF-8");
        let mut lines = text.lines().peekable();
        let mut ids = Vec::new();
        while let Some(line) = lines.next() {
            if let Some(id) = line.strip_prefix(r#"      "id": ""#) {
                match lines.peek().copied() {
                    Some(r#"      "kind": "fault","#) => {
                        ids.push(id.strip_suffix(r#"","#).unwrap())
                    }
                    Some(r#"      "kind": "routine","#) => (),
                    _ => panic!("expected a canonical bundle kind"),
                }
            }
        }
        ids
    }

    #[test]
    fn engine_pin_is_the_tracked_file() {
        assert!(is_commit(ENGINE_PIN));
        assert_eq!(include_str!("../ENGINE_PIN").trim(), ENGINE_PIN);
    }

    #[test]
    fn retired_ids_are_the_tracked_file_and_are_not_found() {
        assert_eq!(RETIRED_IDS, std::fs::read("retired-ids.json").unwrap());
        let text = core::str::from_utf8(RETIRED_IDS).expect("the list is UTF-8");
        let ids: Vec<&str> = text
            .lines()
            .filter_map(|line| line.trim().strip_prefix(r#""id": ""#)?.strip_suffix(r#"","#))
            .collect();
        assert!(!ids.is_empty(), "no id was read from the list");
        // Every entry has one retired_in, so a layout this reader does not know fails here.
        assert_eq!(ids.len(), text.matches(r#""retired_in""#).count());
        for id in ids {
            assert!(bundle(id).is_none(), "{id} is retired and also in the registry");
        }
    }

    #[test]
    fn library_commit_is_a_full_commit_when_known() {
        if let Some(commit) = LIBRARY_COMMIT {
            assert!(is_commit(commit), "not a commit: {commit}");
        }
    }

    #[test]
    fn bundles_are_exactly_the_fault_rows_in_id_order() {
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

    #[test]
    fn debug_shows_the_id_and_the_lengths_not_the_files() {
        let found = bundle("AHU-0001").expect("the library has AHU-0001");
        let expected = std::format!(
            "Bundle {{ id: \"AHU-0001\", family: \"ahu\", graph_len: {}, vectors_len: {}, \
             card_len: {} }}",
            found.graph().len(),
            found.vectors().len(),
            found.card().len()
        );
        assert_eq!(std::format!("{found:?}"), expected);
    }
}

#[cfg(test)]
mod build_script_tests {
    //! The cases of the build script's commit search, on trees made in a temporary directory.

    use super::build_script::library_commit;
    use std::fs;
    use std::path::{Path, PathBuf};
    use std::string::String;
    use std::vec::Vec;

    const OLD: &str = "1111111111111111111111111111111111111111";
    const NEW: &str = "2222222222222222222222222222222222222222";

    /// A directory removed when the test ends.
    struct Tree(PathBuf);

    impl Tree {
        fn new(name: &str) -> Self {
            let path = std::env::temp_dir().join(std::format!(
                "ocl-build-script-{}-{name}",
                std::process::id()
            ));
            let _ = fs::remove_dir_all(&path);
            fs::create_dir_all(&path).expect("a temporary directory");
            Self(path)
        }

        fn write(&self, relative: &str, text: &str) {
            let path = self.0.join(relative);
            fs::create_dir_all(path.parent().expect("a parent")).expect("a directory");
            fs::write(path, text).expect("a file");
        }
    }

    impl Drop for Tree {
        fn drop(&mut self) {
            let _ = fs::remove_dir_all(&self.0);
        }
    }

    /// The commit found under `root` and the watched paths, relative to `base`. Every watched
    /// path exists: cargo would treat a missing one as changed on every run.
    fn search(root: &Path, base: &Path) -> (Option<String>, Vec<String>) {
        let mut watched = Vec::new();
        let commit = library_commit(root, &mut watched);
        let relative = watched
            .iter()
            .map(|path| {
                assert!(path.exists(), "watched but missing: {}", path.display());
                let path = path.strip_prefix(base).expect("inside the tree");
                String::from(path.to_str().expect("UTF-8"))
            })
            .collect();
        (commit, relative)
    }

    #[test]
    fn nothing_to_read_gives_none_and_watches_nothing() {
        let tree = Tree::new("vendored");
        assert_eq!(search(&tree.0, &tree.0), (None, Vec::new()));
    }

    #[test]
    fn a_clean_packaging_record_gives_its_commit() {
        let tree = Tree::new("packaged-clean");
        tree.write(
            ".cargo_vcs_info.json",
            &std::format!(
                "{{\n  \"git\": {{\n    \"sha1\": \"{OLD}\"\n  }},\n  \"path_in_vcs\": \"\"\n}}"
            ),
        );
        let (commit, watched) = search(&tree.0, &tree.0);
        assert_eq!(commit.as_deref(), Some(OLD));
        assert_eq!(watched, [".cargo_vcs_info.json"]);
    }

    #[test]
    fn a_dirty_packaging_record_gives_none_even_beside_a_checkout() {
        let tree = Tree::new("packaged-dirty");
        tree.write(
            ".cargo_vcs_info.json",
            &std::format!("{{\"git\": {{\"sha1\": \"{OLD}\", \"dirty\": true}}}}"),
        );
        tree.write(".git/HEAD", &std::format!("{NEW}\n"));
        let (commit, watched) = search(&tree.0, &tree.0);
        assert_eq!(commit, None);
        assert_eq!(watched, [".cargo_vcs_info.json"]);
    }

    #[test]
    fn a_detached_head_gives_its_commit() {
        let tree = Tree::new("detached");
        tree.write(".git/HEAD", &std::format!("{OLD}\n"));
        let (commit, watched) = search(&tree.0, &tree.0);
        assert_eq!(commit.as_deref(), Some(OLD));
        assert_eq!(watched, [".git/HEAD"]);
    }

    #[test]
    fn a_loose_branch_wins_over_a_packed_entry() {
        let tree = Tree::new("loose");
        tree.write(".git/HEAD", "ref: refs/heads/main\n");
        tree.write(".git/refs/heads/main", &std::format!("{NEW}\n"));
        tree.write(".git/packed-refs", &std::format!("{OLD} refs/heads/main\n"));
        let (commit, watched) = search(&tree.0, &tree.0);
        assert_eq!(commit.as_deref(), Some(NEW));
        assert_eq!(watched, [".git/HEAD", ".git/refs/heads/main"]);
    }

    #[test]
    fn a_packed_branch_watches_the_packed_file_and_where_a_loose_ref_would_appear() {
        let tree = Tree::new("packed");
        tree.write(".git/HEAD", "ref: refs/heads/topic/work\n");
        fs::create_dir_all(tree.0.join(".git/refs/heads")).expect("a directory");
        tree.write(
            ".git/packed-refs",
            &std::format!(
                "# pack-refs with: peeled fully-peeled sorted\n{OLD} refs/heads/topic/work\n"
            ),
        );
        let (commit, watched) = search(&tree.0, &tree.0);
        assert_eq!(commit.as_deref(), Some(OLD));
        assert_eq!(
            watched,
            [".git/HEAD", ".git/refs/heads", ".git/packed-refs"]
        );
    }

    #[test]
    fn a_loose_ref_that_is_itself_symbolic_gives_none() {
        let tree = Tree::new("symbolic");
        tree.write(".git/HEAD", "ref: refs/heads/main\n");
        tree.write(".git/refs/heads/main", "ref: refs/heads/other\n");
        tree.write(".git/packed-refs", &std::format!("{OLD} refs/heads/main\n"));
        let (commit, _) = search(&tree.0, &tree.0);
        assert_eq!(commit, None);
    }

    #[test]
    fn a_linked_worktree_reads_its_branch_in_the_common_directory() {
        let tree = Tree::new("worktree");
        tree.write("repo/.git/refs/heads/main", &std::format!("{NEW}\n"));
        // A stale file of the same name in the worktree's own directory is not a branch.
        tree.write(
            "repo/.git/worktrees/wt/refs/heads/main",
            &std::format!("{OLD}\n"),
        );
        tree.write("repo/.git/worktrees/wt/HEAD", "ref: refs/heads/main\n");
        tree.write("repo/.git/worktrees/wt/commondir", "../..\n");
        tree.write("wt/.git", "gitdir: ../repo/.git/worktrees/wt\n");
        let (commit, watched) = search(&tree.0.join("wt"), &tree.0);
        assert_eq!(commit.as_deref(), Some(NEW));
        assert_eq!(
            watched,
            [
                "wt/.git",
                "wt/../repo/.git/worktrees/wt/HEAD",
                "wt/../repo/.git/worktrees/wt/commondir",
                "wt/../repo/.git/worktrees/wt/../../refs/heads/main",
            ]
        );
    }
}
