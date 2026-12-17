.PHONY: all clean

all:
	pdflatex -interaction=nonstopmode paper.tex
	bibtex paper
	pdflatex -interaction=nonstopmode paper.tex
	pdflatex -interaction=nonstopmode paper.tex

clean:
	rm -f *.aux *.bbl *.blg *.log *.out *.toc *.vtc
