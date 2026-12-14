# Shared helpers for analysis entrypoints. Sourced with CWD at the repo root.
suppressPackageStartupMessages(library(DBI))

`%||%` <- function(a, b) if (is.null(a) || length(a) == 0) b else a

# Choose the data backend from the environment:
#   - in AoU (WORKSPACE_CDR set): BigQuery over the real CDR
#   - locally: DuckDB over the Eunomia synthetic dataset
# Both return a DBI connection, so the same SQL runs against either.
#
# BigQuery INT64 comes back as bit64::integer64, not R's 32-bit integer: with
# bigrquery's default, any value over ~2.1 billion (row counts of big wearables
# tables, table sizes in bytes) silently becomes NA. integer64 prints and sums
# fine, but convert with as.numeric() before modelling (t.test, lm, ...).
pick_connection <- function() {
  cdr <- Sys.getenv("WORKSPACE_CDR", "")
  if (nzchar(cdr)) {
    suppressPackageStartupMessages(library(bigrquery))
    parts <- strsplit(cdr, "\\.")[[1]]
    DBI::dbConnect(
      bigrquery::bigquery(),
      project = parts[1], dataset = parts[2],
      billing = Sys.getenv("GOOGLE_CLOUD_PROJECT"),
      bigint = "integer64"
    )
  } else {
    suppressPackageStartupMessages(library(duckdb))
    DBI::dbConnect(duckdb_driver(), dbdir = "data/eunomia.duckdb", read_only = TRUE)
  }
}

# Newer duckdb prints a multi-line notice about its temp home on every connect,
# which would land in summary.md. Opt out where the installed version supports it.
duckdb_driver <- function() {
  if ("shared_home" %in% names(formals(duckdb::duckdb))) duckdb::duckdb(shared_home = FALSE)
  else duckdb::duckdb()
}

# Format participant counts for output under AoU's dissemination policy:
# counts of 1-20 are never shown (rendered "<=20"); 0 and >20 get thousands
# separators. Accepts integer, double, or integer64. Use it for every count you
# print, including group sizes and table cells.
fmt_count <- function(n) {
  v <- suppressWarnings(as.numeric(n))
  digits <- if (inherits(n, "integer64")) as.character(n)
            else format(round(v), scientific = FALSE, trim = TRUE)
  out <- gsub("(\\d)(?=(\\d{3})+$)", "\\1,", digits, perl = TRUE)
  out[!is.na(v) & v >= 1 & v <= 20] <- "<=20"
  out[is.na(v)] <- "NA"
  out
}

# Run `sql` once and keep the result in a cache that outlives the session/VM.
#
# The file key is the first 12 hex chars of sha256(CDR id + SQL), so editing the
# query or moving to a new CDR release makes a new entry rather than silently
# reusing a stale one. Each entry is <name>_<key>.csv, a <name>_<key>.sql
# sidecar with the exact query, and a row in manifest.csv (`make cache-list`).
#
# CACHE_ROOT defaults to data/cache (gitignored); in Workbench point it at the
# bucket mount (make setup-workspace CACHE_ROOT=...). The cache stays inside the
# secure environment and never crosses the air-gap. Prefer caching aggregates.
#
# Note: CSV round-trips lose types. Dates come back as character, and integer64
# as double. Re-type columns after reading if it matters.
cached_query <- function(con, sql, name, experiment = "",
                         cache_root = Sys.getenv("CACHE_ROOT", "data/cache"),
                         refresh = FALSE) {
  suppressPackageStartupMessages(library(digest))
  if (!grepl("^[A-Za-z0-9_-]+$", name)) stop("cached_query: name must match [A-Za-z0-9_-]+")
  cdr <- Sys.getenv("WORKSPACE_CDR", "local-eunomia")
  backend <- if (inherits(con, "BigQueryConnection")) "bigquery"
             else if (inherits(con, "duckdb_connection")) "duckdb" else class(con)[1]
  key <- substr(digest::digest(paste0(cdr, "\n", sql), algo = "sha256", serialize = FALSE), 1, 12)
  dir.create(cache_root, showWarnings = FALSE, recursive = TRUE)
  stem <- file.path(cache_root, paste0(name, "_", key))
  csv <- paste0(stem, ".csv")

  if (file.exists(csv) && !refresh) {
    message("[cache] hit: ", name, " (", key, ")")
    return(utils::read.csv(csv, stringsAsFactors = FALSE))
  }

  t0 <- Sys.time()
  dat <- DBI::dbGetQuery(con, sql)
  secs <- as.numeric(difftime(Sys.time(), t0, units = "secs"))
  # integer64 doesn't survive write.csv reliably; write its exact digits.
  for (col in names(dat)) if (inherits(dat[[col]], "integer64")) dat[[col]] <- as.character(dat[[col]])
  utils::write.csv(dat, csv, row.names = FALSE)
  writeLines(sql, paste0(stem, ".sql"))

  manifest <- file.path(cache_root, "manifest.csv")
  row <- data.frame(
    name = name, key = key, backend = backend, cdr = cdr,
    experiment = experiment %||% "",
    created_utc = format(Sys.time(), "%Y-%m-%d %H:%M:%S UTC", tz = "UTC"),
    rows = nrow(dat), query_seconds = round(secs, 1), file = basename(csv)
  )
  utils::write.table(row, manifest, sep = ",", row.names = FALSE, qmethod = "double",
                     col.names = !file.exists(manifest), append = file.exists(manifest))
  message("[cache] stored: ", name, " (", key, "), ", nrow(dat), " rows in ", round(secs, 1), "s")
  utils::read.csv(csv, stringsAsFactors = FALSE)
}

# SHA-256 truncated — fallback only, for the rare case an id must be named in
# output. Row-level output should not cross the air-gap at all.
hash_id <- function(x) {
  suppressPackageStartupMessages(library(digest))
  substr(digest::digest(as.character(x), algo = "sha256"), 1, 12)
}
