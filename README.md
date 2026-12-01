# Everse metadata schemas

[![DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.17736584-blue)](https://doi.org/10.5281/zenodo.17736584)

A repository to describe metadata schemas used in the EVERSE project.

We currently have 4 main schemas:
- Quality assessment schema: https://w3id.org/everse/rsqa/. Used to describe assessment results from tools
- Quality indicators schema: https://w3id.org/everse/rsqi/. Used to describe indicators and their purpose.
- Quality dimensions schema: https://w3id.org/everse/rsqd/. Used to describe dimensions associated with indicators
- Research Software schema: https://w3id.org/everse/rs/. Used to describe software tools in the TechRadar

Most of these schemas will reuse existing vocabularies such as Schema.org.

https://everse.software/schemas/

## Versioning & Release Policy

This repository uses **Semantic Versioning** for each schema. This means the `software` schema and the `indicators` schema have their own version numbers and release cycles.

### 1. Versioning logic

We follow [SemVer 2.0.0](https://semver.org/) convention.

### 2. Directory structure

To ensure stable URLs, we maintain the following structure:

```text
/schemas
  /[schema-name]
    /1.0.0      <-- Immutable snapshot of version 1.0.0
    /1.1.0      <-- Immutable snapshot of version 1.1.0
    /dev        <-- Development version
```


### 3. Developing and releasing a new schema version
(for maintainers)

Changes to the schemas are made in the `dev` directories. **NEVER** modify a previous version (e.g. `schemas/software/v0.1.0`) directory.

Follow these steps to release a a new version (e.g., updating the `software` schema from `v1.1.0` to `v1.2.0`).

1. Copy the contents of `dev` into the `v1.2.0` folder:
```bash
cp -r schemas/software/dev schemas/software/latest
cp -r schemas/software/dev schemas/software/v1.2.0
```


2. Commit your changes:
```bash
git add schemas/software/latest
git add schemas/software/v1.2.0
git commit -m "software release v1.2.0"`
```

3. Create a **prefixed git tag**. This is crucial for independent releases:
```bash
git tag -a software/v1.2.0 -m "Release software schema v1.2.0"
git push origin software/v1.2.0
```

4. Create the GitHub Release

    - Go to the **Releases** section of the repository.
    - Draft a new release and select the tag `software/v1.2.0`.
    - Title the release: `Software Schema v1.2.0`.
    - Include a brief changelog of what was added or changed.


