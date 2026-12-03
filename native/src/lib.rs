//! Grandpa's fast parts, written in Rust.
//!
//! Python stays in charge of everything; these functions do the two jobs
//! where a plain Python loop is slow on a big input:
//!
//! * `find_files`: walk folders on several threads and match file names
//!   (the "find my file" search), skipping the same folders Python skips.
//! * `dot` / `top_k`: similarity between embedding vectors (memory and
//!   knowledge search), `top_k` scoring many vectors at once on all cores.
//!
//! Every function has a Python twin in `grandpa.core.native`, used when this
//! module is not installed, so Grandpa works the same either way.

use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};

use ignore::{WalkBuilder, WalkState};
use pyo3::prelude::*;
use rayon::prelude::*;

/// Does `name` match `needle` the way `backend.files.paths._matches_query`
/// does: the whole needle inside "name suffix", or every word of it.
fn matches(name: &str, needle: &str) -> bool {
    let lower = name.to_lowercase();
    let suffix = match lower.rfind('.') {
        Some(i) if i > 0 => &lower[i..],
        _ => "",
    };
    let haystack = format!("{lower} {suffix}");
    if haystack.contains(needle) {
        return true;
    }
    let mut terms = needle.split_whitespace().peekable();
    if terms.peek().is_none() {
        return false;
    }
    terms.all(|term| haystack.contains(term))
}

/// Paths under `roots` whose name matches `needle` (already lower case),
/// at most `limit`. Folders named in `skip_dirs` or starting with "." are
/// not entered. Unreadable folders are passed over, never an error.
#[pyfunction]
#[pyo3(signature = (roots, needle, skip_dirs, limit))]
fn find_files(
    py: Python<'_>,
    roots: Vec<String>,
    needle: String,
    skip_dirs: Vec<String>,
    limit: usize,
) -> Vec<String> {
    py.detach(|| {
        let needle = needle.trim().to_lowercase();
        if needle.is_empty() || roots.is_empty() || limit == 0 {
            return Vec::new();
        }
        let skip: Arc<Vec<String>> =
            Arc::new(skip_dirs.iter().map(|s| s.to_lowercase()).collect());
        let mut builder = WalkBuilder::new(&roots[0]);
        for root in &roots[1..] {
            builder.add(root);
        }
        builder
            .standard_filters(false)
            .follow_links(false)
            .filter_entry(move |entry| {
                let is_dir = entry.file_type().map(|t| t.is_dir()).unwrap_or(false);
                if !is_dir || entry.depth() == 0 {
                    return true;
                }
                let name = entry.file_name().to_string_lossy().to_lowercase();
                !(name.starts_with('.') || skip.iter().any(|s| *s == name))
            });
        let found = Arc::new(Mutex::new(Vec::new()));
        let count = Arc::new(AtomicUsize::new(0));
        builder.build_parallel().run(|| {
            let found = Arc::clone(&found);
            let count = Arc::clone(&count);
            let needle = needle.clone();
            Box::new(move |result| {
                if count.load(Ordering::Relaxed) >= limit {
                    return WalkState::Quit;
                }
                let Ok(entry) = result else {
                    return WalkState::Continue;
                };
                if entry.depth() == 0 {
                    return WalkState::Continue; // the root itself
                }
                let name = entry.file_name().to_string_lossy();
                if matches(&name, &needle) {
                    if count.fetch_add(1, Ordering::Relaxed) < limit {
                        let path = entry.path().to_string_lossy().into_owned();
                        found.lock().unwrap().push(path);
                    } else {
                        return WalkState::Quit;
                    }
                }
                WalkState::Continue
            })
        });
        let out = found.lock().unwrap().clone();
        out
    })
}

fn dot_f32(a: &[f32], b: &[f32]) -> f32 {
    a.iter().zip(b).map(|(x, y)| x * y).sum()
}

/// Dot product of two vectors of the same length (cosine similarity for
/// normalised embeddings); 0.0 when the lengths differ or one is empty.
#[pyfunction]
fn dot(a: Vec<f32>, b: Vec<f32>) -> f32 {
    if a.is_empty() || a.len() != b.len() {
        return 0.0;
    }
    dot_f32(&a, &b)
}

/// The `k` best `(index, score)` pairs of `query` against every vector,
/// best first, scored on all cores. Vectors of another length are skipped.
#[pyfunction]
fn top_k(py: Python<'_>, query: Vec<f32>, vectors: Vec<Vec<f32>>, k: usize) -> Vec<(usize, f32)> {
    py.detach(|| {
        if query.is_empty() || k == 0 {
            return Vec::new();
        }
        let mut scored: Vec<(usize, f32)> = vectors
            .par_iter()
            .enumerate()
            .filter(|(_, v)| v.len() == query.len())
            .map(|(i, v)| (i, dot_f32(&query, v)))
            .collect();
        scored.sort_by(|a, b| b.1.total_cmp(&a.1).then(a.0.cmp(&b.0)));
        scored.truncate(k);
        scored
    })
}

#[pymodule]
fn grandpa_native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(find_files, m)?)?;
    m.add_function(wrap_pyfunction!(dot, m)?)?;
    m.add_function(wrap_pyfunction!(top_k, m)?)?;
    m.add("VERSION", env!("CARGO_PKG_VERSION"))?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::matches;

    #[test]
    fn whole_needle_or_every_word() {
        assert!(matches("Report-2024.PDF", "report"));
        assert!(matches("report.pdf", "report pdf"));
        assert!(!matches("notes.txt", "report"));
        assert!(!matches("notes.txt", "   "));
    }
}
