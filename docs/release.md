# Releasing a new version

This project uses **PyPI trusted publishing** (OIDC) — no API tokens are stored in the repo.

## One-time setup (per project)

1. Create a PyPI account at https://pypi.org/account/register/ (free).
2. On PyPI, go to **Your projects → Publishing → Add a new pending publisher** and enter:
   - **PyPI Project Name**: `marauders-mischief`
   - **Owner**: `sindreespeland`
   - **Repository name**: `marauders-mischief`
   - **Workflow name**: `release.yml`
   - **Environment name**: *(leave blank)*
3. Submit. PyPI now trusts GitHub Actions runs from this repo's `release.yml` to publish releases.

After the first successful publish, the "pending publisher" becomes a real publisher tied to the project.

## Cutting a release

Once the trusted publisher is set up:

```bash
# 1. Bump the version in pyproject.toml (and src/mar/__init__.py __version__)
#    Use semantic versioning: 0.1.0, 0.1.1, 0.2.0, 1.0.0, etc.

# 2. Commit the bump
git add pyproject.toml src/mar/__init__.py
git commit -m "chore(release): bump to v0.1.0"
git push

# 3. Tag and push
git tag v0.1.0
git push --tags
```

The `release.yml` workflow fires on the tag push:

1. Runs the test suite (must pass)
2. Runs ruff (must pass)
3. Verifies the tag matches `pyproject.toml` version
4. Builds sdist + wheel via `uv build`
5. Publishes to PyPI via trusted publishing
6. Drafts a GitHub Release with the dist files attached

Tags containing a `-` (e.g. `v0.2.0-rc1`) are marked as pre-releases on GitHub.

## After publishing

Verify:

```bash
pipx install marauders-mischief
mar --version          # should match the new tag
mkdir /tmp/test && cd /tmp/test
mar init               # should scaffold the harness
```

## Rollback

PyPI does not support deleting a version once it's published (only yanking). If a release is broken:

1. Yank the version on PyPI (PyPI → Project → Manage → Yank). Existing installs keep working; new `pip install` resolves to the previous version.
2. Cut a fix release: bump the patch version, tag, push.
