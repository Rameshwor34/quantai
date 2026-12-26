# Shared navigation and private workspace accessibility (M2433–2440)

No new route or receipt page. Base 64515bd744b6760c73760f81f9a4b3261390b731. Existing route inventory and static base path unchanged. Existing SiteHeader had six desktop groups but mobile only all-route search, no evidence-mode filter, no arrow navigation of results, potential focus loss when a responsive trigger disappeared. Individual local tools implement clear actions, but no shared workspace reset or explicit persisted-history reset boundary.

1. Shared directory filters intersect category + evidence mode + search, accessible on mobile and desktop; exact current catalogue used, no forked inventory.
2. Bounded literal query handling, invalid mode/group and control/overlong input rejected; no silent term truncation in new directory. No search persistence, fetch or prefetch.
3. Keyboard result navigation from search Up/Down and among links Up/Down/Home/End, normal Tab/Enter preserved, no forced navigation, explicit help/status.
4. Responsive disclosure state and focus return: mobile retains expanded state even after category filter, viewport-changing hidden trigger restores focus to visible alternate; Escape/outside behavior retained.
5. Existing navigation focus-target session storage uses only explicit route href; one-shot stale value removed on route change. Static subpath route focus and current page preserved.
6. Shared private local-review and local-validation workspace reset remounts current local tool subtree, clearing local file controls, declarations and results without reading them, no network. Nonlocal routes do not get reset control. No secure memory erasure claim; original files/downloads/print/browser history not erased.
7. Persisted pageshow handler resets local workspace on browser back-forward cache restoration; explicit directory warning and local workspace disclosure. Real browser Back across validate/forecast returns without stale result; simulated persisted pageshow event additionally tests handler.
8. Actual Chrome 320/390/768/1280/1536 viewport bounds, exact dynamic filters, hostile search, keyboard focus and reset using generated local file; offline zero HTTP and storage mutation. Existing v40 browser navigation/landing/lazy risk table behavior retained; exact generic quality/base path tests and static build. No real private/customer file, deployment or trading.

The reset control remounts React state only. It cannot promise memory sanitization or remove copies already saved outside the page. Use each local tool's own evidence/rights disclosures before selecting inputs.
