//! Finds the commit this package is built from and hands it to the library as
//! `OCL_LIBRARY_COMMIT`.
//!
//! A commit cannot hold its own hash, so the library commit is not a tracked constant. It is
//! read here, at build time, from the files beside the manifest and with no program run:
//!
//! 1. `.cargo_vcs_info.json`, which `cargo package` writes into a packaged crate;
//! 2. the checkout's `.git`, which a Cargo git dependency and a plain clone both have.
//!
//! When neither names a 40-hex commit the variable is not set and the library's
//! `LIBRARY_COMMIT` is `None`. Nothing here reads a bundle.

#![forbid(unsafe_code)]

use std::env;
use std::fs;
use std::path::{Path, PathBuf};

fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    println!("cargo:rerun-if-changed=.cargo_vcs_info.json");
    let Some(root) = env::var_os("CARGO_MANIFEST_DIR").map(PathBuf::from) else {
        return;
    };
    let commit = packaged_commit(&root).or_else(|| checkout_commit(&root));
    if let Some(commit) = commit {
        println!("cargo:rustc-env=OCL_LIBRARY_COMMIT={commit}");
    }
}

/// Whether the text is one full commit id in lower-case hex.
fn is_commit(text: &str) -> bool {
    text.len() == 40 && text.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f'))
}

/// The commit `cargo package` recorded, read without a JSON parser: the first quoted
/// 40-hex string after the key `sha1`.
fn packaged_commit(root: &Path) -> Option<String> {
    let text = fs::read_to_string(root.join(".cargo_vcs_info.json")).ok()?;
    let after_key = text.split_once("\"sha1\"")?.1;
    after_key
        .split('"')
        .map(str::trim)
        .find(|part| is_commit(part))
        .map(str::to_owned)
}

/// The commit the checkout's `HEAD` names. The checkout must be this package's own: a
/// `.git` found only in a directory above the manifest belongs to something else.
fn checkout_commit(root: &Path) -> Option<String> {
    let git_dir = git_dir(root)?;
    let head_path = git_dir.join("HEAD");
    println!("cargo:rerun-if-changed={}", head_path.display());
    let head = fs::read_to_string(head_path).ok()?;
    let head = head.trim();
    if is_commit(head) {
        return Some(head.to_owned());
    }
    let reference = head.strip_prefix("ref: ")?.trim();
    if reference
        .split('/')
        .any(|part| part.is_empty() || part == "..")
    {
        return None;
    }
    // A linked worktree keeps its refs in the repository it was added from.
    let common = fs::read_to_string(git_dir.join("commondir"))
        .ok()
        .map(|text| git_dir.join(text.trim()))
        .unwrap_or_else(|| git_dir.clone());
    for base in [&git_dir, &common] {
        let loose = base.join(reference);
        println!("cargo:rerun-if-changed={}", loose.display());
        if let Ok(text) = fs::read_to_string(&loose) {
            let text = text.trim();
            if is_commit(text) {
                return Some(text.to_owned());
            }
        }
    }
    let packed = fs::read_to_string(common.join("packed-refs")).ok()?;
    packed.lines().find_map(|line| {
        let (commit, name) = line.split_once(' ')?;
        (name.trim() == reference && is_commit(commit)).then(|| commit.to_owned())
    })
}

/// The git directory of the checkout at `root`: `.git` itself, or the directory a `.git`
/// file points at (a linked worktree or a submodule).
fn git_dir(root: &Path) -> Option<PathBuf> {
    let dot_git = root.join(".git");
    if dot_git.is_dir() {
        return Some(dot_git);
    }
    let text = fs::read_to_string(&dot_git).ok()?;
    let target = Path::new(text.trim().strip_prefix("gitdir: ")?.trim());
    Some(if target.is_absolute() {
        target.to_owned()
    } else {
        root.join(target)
    })
}
