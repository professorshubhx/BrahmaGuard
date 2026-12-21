# Contributing

Create a branch from main. Follow the README development setup and run python -m pytest -q with the virtual environment active. Add a regression test for changed behavior. Use synthetic data only. Keep local exports and reports in ignored local/ or runs/ folders.

Describe the change and the tests run in your pull request. Document any changes to schema, verdict precedence or exit codes. The live Docker suite is optional and documented in docs/upgrade.md.
