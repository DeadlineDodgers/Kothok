# ADR-0026: Approve source text and pin knowledge to agent versions

**Status:** Accepted (2026-12-23) · **Date:** 2026-12-07  
**Deciders:** Md Hasan Jamil (`@j-ami-l`), Samidul Islam (`@cmidul`), Muhammad Rahatul Islam (`@islamrahat`)  
**Related:** SRS FR-3.06, FR-3.08, FR-4.11, FR-5.07, FR-12.04, FR-12.06; ADR-0003, ADR-0010, ADR-0011

## Context
Answers may use only approved content, but only facts had an approval status. Source text became searchable as soon as it was embedded. Facts were also shared by every agent version, so an approved change reached customers before the retest had run, and keeping the old agent version live did not keep the old knowledge.

## Decision
1. **Source text is approved too.** Every chunk has a `review_status`. An owner or reviewer approves the text of a source as a whole; after a re-crawl, they approve each changed page. Only approved chunks and approved facts can be retrieved.
2. **Knowledge is released in numbered sets.** A *knowledge release* is a number per workspace. Approved changes are collected into the next release. Facts and chunks are never changed in place: each row stores the release where it starts (`release_from`) and the release where it stops being used (`release_to`, empty while current).
3. **Every agent version is pinned to one release.** Retrieval, fact lookup, and the answer cache use only rows valid in that release: `release_from <= R AND (release_to IS NULL OR release_to > R)`. Redis cache keys include the workspace and the release number.
4. **A knowledge change creates a candidate version.** The candidate uses the same configuration with the new release and runs the test suite. The live version keeps its old release until the candidate is Ready and the owner publishes it.
5. **Deletion takes effect at once.** Deleting a source removes its chunks, facts, files, and linked cache entries from every release, including the live one, and starts a retest. The live agent then says it is not sure instead of using deleted content.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Numbered releases with valid ranges** | The tested knowledge is exactly the live knowledge; rollback works; no copied rows; one extra filter in the same query | Every knowledge query needs the filter |
| Copy all facts and chunks for each version | Simple queries | Copies and re-indexes everything for a one-word change |
| One shared set of approved facts | Simplest | Untested changes reach customers; rollback does not restore knowledge |
| Approve facts only, never retrieve source text | Less to approve | Loses long answers (policies, Islamic articles) that do not fit a fact |

## Consequences
- **Positive:** the Readiness Score describes exactly what customers get.
- **Negative:** a corrected price reaches customers only after the retest and publishing. Reviewer approval is needed again for each new bank or Islamic version.
- **Follow-up:** the F3 design defines the approval screen and what happens to text that contains a rejected or conflicting fact. The F4 design puts the release filter in `retrieval.sql`.

## Verification
Tests: an unapproved chunk is never retrieved; a changed fact is invisible to the live version until the candidate is published; rollback restores the old answer; deleted content is not used by any version.
