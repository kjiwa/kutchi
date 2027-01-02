check:
	uv run ruff check .
	uv run ruff format --check .
	uv run python -m unittest discover -s tests
	node --test site/search.test.mjs

fixture:
	uv run python site/fixture.py site/_site
	uv run python site/fonts.py site/_site

site:
	rm -rf site/_site
	uv run python site/build.py site/_site
	uv run python site/fonts.py site/_site
	uv run python site/links.py site/_site
	uv run python site/personal.py site/_site

serve:
	uv run python -m http.server --directory site/_site 8000

.PHONY: check fixture site serve
