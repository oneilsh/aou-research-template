#!/usr/bin/env Rscript
# Build the local synthetic OMOP fixture at data/eunomia.duckdb (gitignored).
#
# Downloads OHDSI's public, Apache-2.0 Eunomia "GiBleed" dataset (a zip of CDM
# CSVs) and loads each CSV into DuckDB with read_csv. No Java, rJava,
# DatabaseConnector or Eunomia package needed: the Eunomia package path broke
# whenever the JVM's CPU architecture differed from R's (e.g. a leftover Intel
# JDK on Apple Silicon).
#
# Trade-off: column types are inferred by DuckDB rather than taken from the CDM
# DDL. That's fine for a dev fixture; don't rely on exact types matching the CDR.
#
# Known data quirk: GiBleed has observation_period rows with no matching person.
# That's the fixture, not a bug in your join.
#
# Override the source with EUNOMIA_URL (e.g. a mirror or a local file:// path).
suppressPackageStartupMessages({ library(DBI); library(duckdb) })

if (getRversion() < "4.4") {
  message("NOTE: R ", getRversion(), " is old. CRAN publishes macOS/Windows binaries ",
          "only for recent R releases; on old R, duckdb compiles from source and often fails.")
}

url <- Sys.getenv("EUNOMIA_URL",
  "https://raw.githubusercontent.com/OHDSI/EunomiaDatasets/main/datasets/GiBleed/GiBleed_5.3.zip")
dir.create("data", showWarnings = FALSE)
out <- "data/eunomia.duckdb"

tmp <- tempfile("eunomia_")
dir.create(tmp)
on.exit(unlink(tmp, recursive = TRUE), add = TRUE)
zip <- file.path(tmp, "eunomia.zip")
message("Downloading ", url)
options(timeout = max(600, getOption("timeout")))
utils::download.file(url, zip, mode = "wb", quiet = TRUE)
utils::unzip(zip, exdir = tmp)

csvs <- list.files(tmp, pattern = "\\.csv$", recursive = TRUE, full.names = TRUE, ignore.case = TRUE)
csvs <- csvs[!grepl("__MACOSX", csvs, fixed = TRUE)]
if (length(csvs) == 0) stop("No CSVs found in ", url)

if (file.exists(out)) file.remove(out)
drv <- if ("shared_home" %in% names(formals(duckdb::duckdb))) duckdb::duckdb(shared_home = FALSE) else duckdb::duckdb()
con <- DBI::dbConnect(drv, dbdir = out)
for (f in csvs) {
  tbl <- tolower(tools::file_path_sans_ext(basename(f)))
  DBI::dbExecute(con, sprintf(
    "CREATE TABLE %s AS SELECT * FROM read_csv(%s, header = true, sample_size = -1)",
    DBI::dbQuoteIdentifier(con, tbl), DBI::dbQuoteString(con, f)))
  # CDM CSVs use UPPERCASE headers; the SQL here (and the CDR) uses lowercase.
  for (col in DBI::dbListFields(con, tbl)) {
    if (col != tolower(col)) {
      DBI::dbExecute(con, sprintf("ALTER TABLE %s RENAME COLUMN %s TO %s",
        DBI::dbQuoteIdentifier(con, tbl), DBI::dbQuoteIdentifier(con, col),
        DBI::dbQuoteIdentifier(con, tolower(col))))
    }
  }
}
tbls <- tolower(DBI::dbListTables(con))
DBI::dbDisconnect(con, shutdown = TRUE)

# Sanity check: confirm core OMOP tables are present.
stopifnot(all(c("person", "condition_occurrence", "concept") %in% tbls))
message("Wrote ", out, " (", length(tbls), " tables). OK: person + condition_occurrence present.")
