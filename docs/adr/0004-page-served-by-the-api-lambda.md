# ADR 0004: Serve the web page from the API's own Lambda

- **Status:** Accepted
- **Date:** 2026-12-23

## Context

v1.0 was an API only, usable through curl or PowerShell. Adding a page for
running scans meant deciding where to host it. The constraints from the
[SRS](../SRS.md):

- **Free tier, and a clean teardown (NFR-3).** The stack is created and
  destroyed for each demo, so both have to stay quick and complete.
- **Everything in Terraform (NFR-4),** including the page itself.
- **A throttled API (NFR-7).** The stage allows 2 requests per second with
  a burst of 5, so loading the page should not use up the allowance that
  scans need.

## Decision

Add a `GET /` route to the existing HTTP API, answered by the existing
Lambda. [`src/page.py`](../../src/page.py) combines the HTML, CSS, and
JavaScript in `src/static/` into one response when Lambda starts, and
returns it with a strict Content-Security-Policy that allows the inlined
style and script by their SHA-256 hashes.

The page is plain HTML, CSS, and JavaScript. One form and one result do
not need a framework, a build step, or npm dependencies to keep updated.

## Alternatives considered

**S3 with CloudFront.** The standard way to host a static site, and the
right one for real traffic: files are cached close to visitors and never
touch Lambda. For this project it adds a bucket, a bucket policy, an
origin access control, and a distribution, and distributions are slow to
create and remove. The page would also be on a different origin from the
API unless CloudFront sat in front of both.

**S3 static website hosting alone.** Simpler, but it only serves plain
HTTP, needs a publicly readable bucket, and needs CORS. A security header
checker should not be served without HTTPS.

**GitHub Pages.** Free, but it needs CORS, sits outside Terraform, and the
API's address changes on every deployment, so the page would have to be
told the new one each time.

## Consequences

**Positive**

- One new Terraform resource, a route. `terraform destroy` still removes
  everything.
- Same origin, so the API needs no CORS configuration.
- The Lambda's IAM permissions do not change.
- Opening the page is one request, and the page passes all six of the
  checks this project grades.

**Negative**

- Opening the page invokes the Lambda, so page loads share the free
  allowance and the throttle with scans. Fine for a demo, wrong for a busy
  site, where S3 with CloudFront would be the better choice.
- The first load after a quiet period waits for a cold start.
- A change to the page means deploying the function again.
