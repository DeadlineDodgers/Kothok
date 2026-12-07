# ADR-0002: Sell directly to businesses; three verticals

**Status:** Proposed (team review pending) · **Date:** 2026-12-01  
**Deciders:** Md Hasan Jamil (proposer); to be accepted by `@j-ami-l`, `@cmidul`, `@islamrahat`  
**Related:** Blueprint v3.0 §1, §4; SRS §1.2

## Context
Blueprint v2.0 targeted agencies reselling white-label agents. The team's actual goal is for business owners to buy the service directly, focused on markets where wrong answers are costly and Bangla matters.

## Decision
Sell directly to businesses. Start with three verticals: **e-commerce** (pilot, lowest risk), **Islamic knowledge sites**, and **banks**. No agency or white-label layer. Each vertical is a *vertical pack* on one shared engine.

## Alternatives considered
| Option | Pros | Cons |
|---|---|---|
| **Direct, three verticals** | Clear buyers; verification is valuable in all three; one engine | Three rule sets to build |
| Agencies (v2.0) | Resellers bring many clients | White-label work; indirect customer contact |
| One generic market | Simplest | Weak differentiation; generic rules |

## Consequences
- **Positive:** simpler product (no reseller portal); domain-specific tests strengthen the verification moat.
- **Negative:** bank sales cycles are long; Islamic content needs scholar review.
- **Follow-up:** vertical packs (`app/verticals/`), reviewer role, vertical requirements (SRS §3.4).

## Verification
Pilot interviews: five per vertical (blueprint §14).
