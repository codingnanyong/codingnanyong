# Contributing Guidelines

Thank you for your interest in contributing to this project. This document provides guidelines for contributing.

## How to Contribute

### Reporting Issues

- Use the [Issue templates](.github/ISSUE_TEMPLATE/) for bug reports or feature requests
- Search existing issues before creating a new one
- Provide clear steps to reproduce for bugs
- Include environment details (OS, versions, etc.) where relevant

### Pull Requests

1. **Fork** the repository and create a branch from `main`
2. **Make changes** following existing code style and conventions
3. **Test** locally as applicable
4. **Commit** with clear, descriptive messages
5. **Open a PR** using the [Pull Request template](.github/PULL_REQUEST_TEMPLATE.md)
6. Reference any related issues in the PR description

### Code Style

- Follow project conventions and existing patterns
- Add docstrings for new functions and modules where appropriate

### Documentation

- Update README when adding new features or configuration
- Document environment variables and configuration options

## Blog post automation

`python3 scripts/update_blog.py` updates the README with up to three posts per
blog. It uses only the Python standard library. A failed feed keeps its previous
posts while the other feed can update. If both feeds fail, the README stays
unchanged and the command exits with an error. GitHub Actions reports feed status
in its run summary; retained posts may be stale until the provider recovers.

Run the regression tests with `python3 -m unittest discover -s tests -v`.

## Questions?

- Open a Discussion for general questions
- Contact: <codingnanyong@gmail.com>

Thanks for contributing!
