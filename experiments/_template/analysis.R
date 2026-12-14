#!/usr/bin/env Rscript
# Stub entrypoint: replace with your analysis. Invoked by the runner as
#   Rscript <this file> --config <run dir>/config.yaml
# Print aggregates only; the runner scrubs what it can, but you are the first line.
suppressPackageStartupMessages({ library(DBI); library(yaml) })
source("framework/shared/utilities.R")

args <- commandArgs(trailingOnly = TRUE)
cfg <- yaml::read_yaml(args[which(args == "--config") + 1])

con <- pick_connection()
on.exit(try(DBI::dbDisconnect(con, shutdown = TRUE), silent = TRUE), add = TRUE)

sql <- paste(readLines(cfg$sql_file), collapse = "\n")
res <- DBI::dbGetQuery(con, sql)

# fmt_count() suppresses AoU-disallowed small counts (1-20) and adds separators.
cat(sprintf("[%s] persons: %s\n", cfg$experiment, fmt_count(res$n_persons)))
