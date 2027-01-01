Each pull request now writes its release note in `changelog.d/`, and the release
prints the notes and deletes the files. Where a repository has `towncrier.toml`,
`make check` refuses a branch without a note; `towncrier create` writes one, and an
`internal` note declares there is none.
