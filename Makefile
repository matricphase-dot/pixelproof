.PHONY: demo test serve bench
demo:      ; python -m pixelproof demo --out bench --n 12
test:      ; python -m pytest -q
serve:     ; python -m pixelproof serve --bench bench
gemini:    ; python -m pixelproof eval --bench bench --model gemini:gemini-2.5-flash --limit 240 --rpm 9 && python -m pixelproof report --bench bench
