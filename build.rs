//! Finds the commit this package is built from and hands it to the library as
//! `OCL_LIBRARY_COMMIT`.
//!
//! A commit cannot hold its own hash, so the library commit is not a tracked constant. It is
//! read here, at build time, from the files beside the manifest and with no program run:
//!
//! 1. `.cargo_vcs_info.json`, which `cargo package` writes into a packaged crate. When it is
//!    there it is the only source: a record that says the sources were dirty gives no commit.
//! 2. Otherwise the checkout's `.git`, which a Cargo git dependency and a plain clone both have.
//!
//! When neither names a 40-hex commit the variable is not set and the library's
//! `LIBRARY_COMMIT` is `None`: a wrong commit is worse than none. A vendored copy
//! (`cargo vendor`) has neither file. Nothing here reads a bundle.
//!
//! Cargo reruns this script when a watched file changes, and treats a watched file that does
//! not exist as changed, so it would rebuild the package on every run. Only files that exist
//! and were read are watched, and where a loose ref may appear later, the nearest directory
//! that exists on its path.

#![forbid(unsafe_code)]

use std::env;
use std::fs;
use std::io::ErrorKind;
use std::path::{Path, PathBuf};

/// The record `cargo package` writes beside the manifest.
const VCS_INFO: &str = ".cargo_vcs_info.json";

/// Ref prefixes a linked worktree keeps in its own git directory; every other ref, the
/// branches among them, lives in the common one.
const PER_WORKTREE: [&str; 3] = ["refs/bisect/", "refs/worktree/", "refs/rewritten/"];

// The library's tests compile this file as a module and call `library_commit` alone.
#[cfg_attr(test, allow(dead_code))]
fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    let Some(root) = env::var_os("CARGO_MANIFEST_DIR").map(PathBuf::from) else {
        return;
    };
    let mut watched = Vec::new();
    let commit = library_commit(&root, &mut watched);
    for path in watched {
        println!("cargo:rerun-if-changed={}", path.display());
    }
    if let Some(commit) = commit {
        println!("cargo:rustc-env=OCL_LIBRARY_COMMIT={commit}");
    }
}

/// The commit of the sources at `root`, pushing every file it read onto `watched`.
pub(crate) fn library_commit(root: &Path, watched: &mut Vec<PathBuf>) -> Option<String> {
    let record = root.join(VCS_INFO);
    match fs::read_to_string(&record) {
        Ok(text) => {
            watched.push(record);
            packaged_commit(&text)
        }
        Err(error) if error.kind() == ErrorKind::NotFound => checkout_commit(root, watched),
        Err(_) => None,
    }
}

/// Whether the text is one full commit id in lower-case hex.
fn is_commit(text: &str) -> bool {
    text.len() == 40 && text.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
}

/// The commit `cargo package` recorded, read without a JSON parser: the first quoted
/// 40-hex string after the key `sha1`. `None` when the record says the sources were dirty.
fn packaged_commit(text: &str) -> Option<String> {
    if let Some((_, after)) = text.split_once("\"dirty\"") {
        let value = after.trim_start().strip_prefix(':')?.trim_start();
        if !value.starts_with("false") {
            return None;
        }
    }
    let after_key = text.split_once("\"sha1\"")?.1;
    after_key
        .split('"')
        .map(str::trim)
        .find(|part| is_commit(part))
        .map(str::to_owned)
}

/// The commit the checkout's `HEAD` names. The checkout must be this package's own: a
/// `.git` found only in a directory above the manifest belongs to something else.
fn checkout_commit(root: &Path, watched: &mut Vec<PathBuf>) -> Option<String> {
    let git_dir = git_dir(root, watched)?;
    let head_path = git_dir.join("HEAD");
    let head = fs::read_to_string(&head_path).ok()?;
    watched.push(head_path);
    let head = head.trim();
    if is_commit(head) {
        return Some(head.to_owned());
    }
    let reference = head.strip_prefix("ref: ")?.trim();
    if !reference.starts_with("refs/")
        || reference
            .split('/')
            .any(|part| part.is_empty() || part == "." || part == "..")
    {
        return None;
    }
    // A linked worktree keeps its branches in the repository it was added from.
    let common_path = git_dir.join("commondir");
    let common = match fs::read_to_string(&common_path) {
        Ok(text) => {
            watched.push(common_path);
            git_dir.join(text.trim())
        }
        Err(error) if error.kind() == ErrorKind::NotFound => git_dir.clone(),
        Err(_) => return None,
    };
    let base = if PER_WORKTREE
        .iter()
        .any(|prefix| reference.starts_with(prefix))
    {
        &git_dir
    } else {
        &common
    };
    let loose = base.join(reference);
    match fs::read_to_string(&loose) {
        Ok(text) => {
            watched.push(loose);
            // A loose ref is the answer: a symbolic ref or anything else that is not a
            // commit gives none, rather than an older packed entry.
            let text = text.trim();
            return is_commit(text).then(|| text.to_owned());
        }
        Err(error) if error.kind() == ErrorKind::NotFound => {}
        Err(_) => return None,
    }
    // The ref is packed. Watch the directory its loose file would appear in, or the nearest
    // one above it that exists, so that the next commit on the branch is seen. The search
    // stops at `refs`: cargo scans a watched directory whole, and the git directory itself
    // changes on every fetch.
    let refs = base.join("refs");
    if let Some(directory) = loose
        .ancestors()
        .skip(1)
        .take_while(|directory| directory.starts_with(&refs))
        .find(|directory| directory.is_dir())
    {
        watched.push(directory.to_owned());
    }
    let packed_path = common.join("packed-refs");
    let packed = fs::read_to_string(&packed_path).ok()?;
    watched.push(packed_path);
    packed.lines().find_map(|line| {
        let (commit, name) = line.split_once(' ')?;
        (name.trim() == reference && is_commit(commit)).then(|| commit.to_owned())
    })
}

/// The git directory of the checkout at `root`: `.git` itself, or the directory a `.git`
/// file points at (a linked worktree or a submodule).
fn git_dir(root: &Path, watched: &mut Vec<PathBuf>) -> Option<PathBuf> {
    let dot_git = root.join(".git");
    if dot_git.is_dir() {
        return Some(dot_git);
    }
    let text = fs::read_to_string(&dot_git).ok()?;
    watched.push(dot_git);
    let target = Path::new(text.trim().strip_prefix("gitdir: ")?.trim());
    Some(if target.is_absolute() {
        target.to_owned()
    } else {
        root.join(target)
    })
}
