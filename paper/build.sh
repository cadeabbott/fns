#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
if command -v latexmk >/dev/null 2>&1; then
    latexmk -pdf -interaction=nonstopmode -halt-on-error fns_report.tex
elif command -v tectonic >/dev/null 2>&1; then
    tectonic fns_report.tex
else
    pdflatex -interaction=nonstopmode -halt-on-error fns_report.tex
    bibtex fns_report
    pdflatex -interaction=nonstopmode -halt-on-error fns_report.tex
    pdflatex -interaction=nonstopmode -halt-on-error fns_report.tex
fi
